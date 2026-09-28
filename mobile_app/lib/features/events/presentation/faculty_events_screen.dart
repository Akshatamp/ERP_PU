import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/config.dart';
import '../../../core/network/api_exception.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/widgets/common.dart';
import '../data/event_repository.dart';

/// Faculty events: every event in the institution (draft/published/
/// cancelled) with create / edit / publish / delete. Students never reach
/// this screen — the server also rejects their write requests.
class FacultyEventsScreen extends ConsumerStatefulWidget {
  const FacultyEventsScreen({super.key});

  @override
  ConsumerState<FacultyEventsScreen> createState() =>
      _FacultyEventsScreenState();
}

class _FacultyEventsScreenState extends ConsumerState<FacultyEventsScreen> {
  String _status = '';
  String _query = '';

  Future<void> _openForm([EventItem? event]) async {
    final saved = await context.push<bool>(
      '/faculty/events/edit',
      extra: event,
    );
    if (saved == true && mounted) {
      ref.invalidate(eventsListProvider);
    }
  }

  Future<void> _publish(EventItem event) async {
    final messenger = ScaffoldMessenger.of(context);
    try {
      final result = await ref
          .read(eventRepositoryProvider)
          .publish(event.id);
      messenger.showSnackBar(
        SnackBar(
          content: Text(
            result.created
                ? 'Published "${result.event.title}" and notified '
                      'the audience.'
                : result.message,
          ),
        ),
      );
      ref.invalidate(eventsListProvider);
    } on ApiException catch (e) {
      messenger.showSnackBar(SnackBar(content: Text(e.message)));
    }
  }

  Future<void> _delete(EventItem event) async {
    final confirmed = await confirmAction(
      context,
      title: 'Delete event?',
      message: '"${event.title}" will be cancelled and removed from '
          'everyone\'s event list. This cannot be undone.',
    );
    if (!confirmed || !mounted) return;
    final messenger = ScaffoldMessenger.of(context);
    try {
      await ref.read(eventRepositoryProvider).delete(event.id);
      messenger.showSnackBar(const SnackBar(content: Text('Event deleted.')));
      ref.invalidate(eventsListProvider);
    } on ApiException catch (e) {
      messenger.showSnackBar(SnackBar(content: Text(e.message)));
    }
  }

  @override
  Widget build(BuildContext context) {
    final notifier = ref.read(eventsListProvider.notifier);
    final state = ref.watch(eventsListProvider);
    return Scaffold(
      appBar: AppBar(title: const Text('Events')),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: () => _openForm(),
        icon: const Icon(Icons.add),
        label: const Text('New event'),
      ),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(12, 8, 12, 8),
            child: FilterChips<String>(
              choices: const {
                '': 'All',
                'draft': 'Draft',
                'published': 'Published',
                'cancelled': 'Cancelled',
              },
              selected: _status,
              onSelected: (v) async {
                setState(() => _status = v);
                await notifier.setStatus(v);
              },
            ),
          ),
          Padding(
            padding: const EdgeInsets.fromLTRB(12, 0, 12, 8),
            child: TextField(
              onChanged: (v) async {
                setState(() => _query = v);
                await notifier.setQuery(v);
              },
              decoration: const InputDecoration(
                isDense: true,
                hintText: 'Search events...',
                prefixIcon: Icon(Icons.search, size: 20),
                border: OutlineInputBorder(),
              ),
            ),
          ),
          Expanded(
            child: RefreshIndicator(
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
                  var items = page.items;
                  if (_query.isNotEmpty) {
                    final q = _query.toLowerCase();
                    items = items
                        .where(
                          (e) =>
                              e.title.toLowerCase().contains(q) ||
                              e.description.toLowerCase().contains(q) ||
                              e.venue.toLowerCase().contains(q),
                        )
                        .toList();
                  }
                  if (items.isEmpty) {
                    final filtered = _status.isNotEmpty || _query.isNotEmpty;
                    return ListView(
                      children: [
                        const SizedBox(height: 120),
                        EmptyView(
                          icon: Icons.event_outlined,
                          message: filtered
                              ? 'No events match this filter.'
                              : 'No events yet — tap "New event" to create '
                                    'one.',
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
                      final event = items[index];
                      return _FacultyEventCard(
                        event: event,
                        onTap: () => _openForm(event),
                        onPublish: () => _publish(event),
                        onDelete: () => _delete(event),
                      );
                    },
                  );
                },
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// Faculty management row: status chip, created-by, overflow menu with
/// publish (drafts) and delete.
class _FacultyEventCard extends StatelessWidget {
  const _FacultyEventCard({
    required this.event,
    required this.onTap,
    required this.onPublish,
    required this.onDelete,
  });

  final EventItem event;
  final VoidCallback onTap;
  final VoidCallback onPublish;
  final VoidCallback onDelete;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final cs = theme.colorScheme;
    final start = Fmt.tryParse(event.startAt);
    final canManage = event.status != 'cancelled';
    return Card(
      margin: EdgeInsets.zero,
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        borderRadius: BorderRadius.circular(14),
        onTap: canManage ? onTap : null,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Padding(
              padding: const EdgeInsets.all(14),
              child: Row(
                children: [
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
                        Text(
                          start == null
                              ? 'No start time'
                              : '${Fmt.dateFull(start)} · ${Fmt.time(event.startAt)}',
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
                        if (event.createdByName.isNotEmpty) ...[
                          const SizedBox(height: 2),
                          Text(
                            'by ${event.createdByName}',
                            style: theme.textTheme.bodySmall?.copyWith(
                              color: cs.outline,
                            ),
                          ),
                        ],
                      ],
                    ),
                  ),
                  const SizedBox(width: 8),
                  StatusChip(status: event.status),
                  if (canManage)
                    PopupMenuButton<String>(
                      tooltip: 'Manage event',
                      onSelected: (v) {
                        switch (v) {
                          case 'edit':
                            onTap();
                          case 'publish':
                            onPublish();
                          case 'delete':
                            onDelete();
                        }
                      },
                      itemBuilder: (context) => [
                        const PopupMenuItem(
                          value: 'edit',
                          child: ListTile(
                            dense: true,
                            leading: Icon(Icons.edit_outlined),
                            title: Text('Edit'),
                          ),
                        ),
                        if (!event.isPublished)
                          const PopupMenuItem(
                            value: 'publish',
                            child: ListTile(
                              dense: true,
                              leading: Icon(Icons.rocket_launch_outlined),
                              title: Text('Publish'),
                            ),
                          ),
                        const PopupMenuItem(
                          value: 'delete',
                          child: ListTile(
                            dense: true,
                            leading: Icon(Icons.delete_outline),
                            title: Text('Delete'),
                          ),
                        ),
                      ],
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