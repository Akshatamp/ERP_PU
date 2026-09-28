import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/config.dart';
import '../../../core/network/api_exception.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/widgets/common.dart';
import '../data/event_repository.dart';

/// Student events: the published events targeted at the student (the server
/// scopes + filters them), newest first, with tap → detail sheet.
class StudentEventsScreen extends ConsumerWidget {
  const StudentEventsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final notifier = ref.read(eventsListProvider.notifier);
    final state = ref.watch(eventsListProvider);
    return Scaffold(
      appBar: AppBar(title: const Text('Events')),
      body: RefreshIndicator(
        onRefresh: notifier.refresh,
        child: state.when(
          skipLoadingOnRefresh: true,
          loading: () =>
              const Center(child: CircularProgressIndicator()),
          error: (e, _) => ListView(
            children: [
              const SizedBox(height: 80),
              ErrorRetryView.fromException(
                ApiException.from(e),
                onRetry: notifier.refresh,
              ),
            ],
          ),
          data: (page) {
            final items = page.items;
            if (items.isEmpty) {
              return ListView(
                children: const [
                  SizedBox(height: 120),
                  EmptyView(
                    icon: Icons.event_outlined,
                    message: 'No events announced for you yet.',
                  ),
                ],
              );
            }
            return ListView.separated(
              itemCount: items.length + (page.hasMore ? 1 : 0),
              separatorBuilder: (_, _) => const SizedBox(height: 10),
              padding: const EdgeInsets.all(12),
              itemBuilder: (context, index) {
                if (index >= items.length) {
                  notifier.loadMore();
                  return const Padding(
                    padding: EdgeInsets.all(16),
                    child: Center(child: CircularProgressIndicator()),
                  );
                }
                final e = items[index];
                return _EventCard(
                  event: e,
                  onTap: () => _showDetail(context, e),
                );
              },
            );
          },
        ),
      ),
    );
  }

  Future<void> _showDetail(BuildContext context, EventItem e) {
    return showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (_) => _EventDetailSheet(event: e),
    );
  }
}

/// Event list card: leading date block, title, venue, optional image strip.
class _EventCard extends StatelessWidget {
  const _EventCard({required this.event, required this.onTap});

  final EventItem event;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final cs = theme.colorScheme;
    final start = Fmt.tryParse(event.startAt);
    return Card(
      margin: EdgeInsets.zero,
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: onTap,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Padding(
              padding: const EdgeInsets.all(14),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  // Date tile: day big, month small.
                  Container(
                    width: 54,
                    padding: const EdgeInsets.symmetric(vertical: 8),
                    decoration: BoxDecoration(
                      color: cs.primaryContainer.withValues(alpha: 0.5),
                      borderRadius: BorderRadius.circular(12),
                    ),
                    child: Column(
                      children: [
                        Text(
                          '${start == null ? '—' : start.day}',
                          style: theme.textTheme.titleLarge?.copyWith(
                            fontWeight: FontWeight.w700,
                            color: cs.primary,
                            height: 1.0,
                          ),
                        ),
                        const SizedBox(height: 2),
                        Text(
                          start == null
                              ? ''
                              : _monthAbbr(start.month),
                          style: theme.textTheme.labelSmall?.copyWith(
                            color: cs.primary,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          event.title,
                          style: theme.textTheme.titleSmall?.copyWith(
                            fontWeight: FontWeight.w700,
                          ),
                          maxLines: 2,
                          overflow: TextOverflow.ellipsis,
                        ),
                        const SizedBox(height: 4),
                        if (start != null)
                          Text(
                            '${Fmt.weekdayShort(start)} · ${Fmt.time(event.startAt)}'
                            '${event.endAt != null && Fmt.tryParse(event.endAt) != null ? ' – ${Fmt.time(event.endAt)}' : ''}',
                            style: theme.textTheme.bodySmall?.copyWith(
                              color: cs.onSurfaceVariant,
                            ),
                          ),
                        if (event.venue.isNotEmpty) ...[
                          const SizedBox(height: 2),
                          Text(
                            event.venue,
                            style: theme.textTheme.bodySmall?.copyWith(
                              color: cs.onSurfaceVariant,
                            ),
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                          ),
                        ],
                      ],
                    ),
                  ),
                ],
              ),
            ),
            if (event.images.isNotEmpty)
              SizedBox(
                height: 96,
                child: ListView.separated(
                  scrollDirection: Axis.horizontal,
                  padding: const EdgeInsets.fromLTRB(14, 0, 14, 12),
                  itemCount: event.images.length,
                  separatorBuilder: (_, _) => const SizedBox(width: 8),
                  itemBuilder: (context, i) => ClipRRect(
                    borderRadius: BorderRadius.circular(10),
                    child: GestureDetector(
                      onTap: () => _viewImage(context, event.images[i]),
                      child: Image.network(
                        _absoluteImage(event.images[i].image),
                        width: 140,
                        fit: BoxFit.cover,
                        errorBuilder: (_, _, _) => Container(
                          width: 140,
                          color: cs.surfaceContainerHighest,
                          child: const Icon(Icons.broken_image_outlined),
                        ),
                      ),
                    ),
                  ),
                ),
              ),
          ],
        ),
      ),
    );
  }

  static String _monthAbbr(int m) =>
      const [
        'Jan',
        'Feb',
        'Mar',
        'Apr',
        'May',
        'Jun',
        'Jul',
        'Aug',
        'Sep',
        'Oct',
        'Nov',
        'Dec',
      ][m - 1];

  static String _absoluteImage(String path) =>
      path.startsWith('http') ? path : '${AppConfig.apiOrigin}$path';

  static void _viewImage(BuildContext context, EventImageItem img) {
    showDialog<void>(
      context: context,
      builder: (_) => Dialog(
        insetPadding: const EdgeInsets.all(12),
        backgroundColor: Colors.black,
        child: Stack(
          children: [
            InteractiveViewer(
              maxScale: 5,
              child: Image.network(
                _absoluteImage(img.image),
                fit: BoxFit.contain,
                errorBuilder: (_, _, _) => const SizedBox(
                  width: 300,
                  height: 300,
                  child: Icon(Icons.broken_image_outlined, color: Colors.white),
                ),
              ),
            ),
            Positioned(
              top: 16,
              right: 16,
              child: IconButton(
                icon: const Icon(Icons.close, color: Colors.white),
                onPressed: () => Navigator.of(context).pop(),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Event detail bottom sheet: full description, audience, image gallery.
class _EventDetailSheet extends StatelessWidget {
  const _EventDetailSheet({required this.event});

  final EventItem event;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final cs = theme.colorScheme;
    final start = Fmt.tryParse(event.startAt);
    final rows = <(String, String)>[
      if (start != null) ('Starts', Fmt.dateFull(start)),
      if (event.endAt != null)
        ('Ends', Fmt.dateFull(event.endAt)),
      if (event.venue.isNotEmpty) ('Venue', event.venue),
      ('Audience', event.audienceLabel),
    ];
    return DraggableScrollableSheet(
      expand: false,
      initialChildSize: 0.62,
      maxChildSize: 0.95,
      builder: (context, scrollController) => SingleChildScrollView(
        controller: scrollController,
        padding: const EdgeInsets.fromLTRB(20, 0, 20, 28),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              event.title,
              style: theme.textTheme.titleLarge?.copyWith(
                fontWeight: FontWeight.w700,
              ),
            ),
            const SizedBox(height: 10),
            if (event.images.isNotEmpty) ...[
              SizedBox(
                height: 180,
                child: ListView.separated(
                  scrollDirection: Axis.horizontal,
                  itemCount: event.images.length,
                  separatorBuilder: (_, _) => const SizedBox(width: 10),
                  itemBuilder: (context, i) {
                    final img = event.images[i];
                    return ClipRRect(
                      borderRadius: BorderRadius.circular(12),
                      child: GestureDetector(
                        onTap: () => _EventDetailSheet._viewImage(context, img),
                        child: Image.network(
                          _absoluteImage(img.image),
                          width: 260,
                          fit: BoxFit.cover,
                          errorBuilder: (_, _, _) => Container(
                            width: 260,
                            color: cs.surfaceContainerHighest,
                            child: const Icon(Icons.broken_image_outlined),
                          ),
                        ),
                      ),
                    );
                  },
                ),
              ),
              const SizedBox(height: 16),
            ],
            for (final (label, value) in rows)
              InfoRow(label: label, value: value),
            const Divider(height: 24),
            if (event.description.isEmpty)
              const Text('No description.')
            else
              Text(
                event.description,
                style: theme.textTheme.bodyMedium,
              ),
            const SizedBox(height: 12),
            Text(
              event.createdByName.isEmpty
                  ? ''
                  : 'Posted by ${event.createdByName}',
              style: theme.textTheme.bodySmall?.copyWith(
                color: cs.onSurfaceVariant,
              ),
            ),
          ],
        ),
      ),
    );
  }

  static String _absoluteImage(String path) =>
      path.startsWith('http') ? path : '${AppConfig.apiOrigin}$path';

  static void _viewImage(BuildContext context, EventImageItem img) {
    showDialog<void>(
      context: context,
      builder: (_) => Dialog(
        insetPadding: const EdgeInsets.all(12),
        backgroundColor: Colors.black,
        child: Stack(
          children: [
            InteractiveViewer(
              maxScale: 5,
              child: Image.network(
                _absoluteImage(img.image),
                fit: BoxFit.contain,
                errorBuilder: (_, _, _) => const SizedBox(
                  width: 300,
                  height: 300,
                  child: Icon(Icons.broken_image_outlined, color: Colors.white),
                ),
              ),
            ),
            Positioned(
              top: 16,
              right: 16,
              child: IconButton(
                icon: const Icon(Icons.close, color: Colors.white),
                onPressed: () => Navigator.of(context).pop(),
              ),
            ),
          ],
        ),
      ),
    );
  }
}