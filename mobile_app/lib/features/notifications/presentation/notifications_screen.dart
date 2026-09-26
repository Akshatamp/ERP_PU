import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_exception.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/widgets/common.dart';
import '../../../theme/app_theme.dart';
import '../data/notification_repository.dart';

/// In-app inbox: unread filter chips, pull-to-refresh, mark-all-read,
/// tap → detail bottom sheet (marks read).
class NotificationsScreen extends ConsumerStatefulWidget {
  const NotificationsScreen({super.key});

  @override
  ConsumerState<NotificationsScreen> createState() =>
      _NotificationsScreenState();
}

class _NotificationsScreenState extends ConsumerState<NotificationsScreen> {
  String _type = '';
  String _priority = '';

  /// Notification ids currently downloading their attached document.
  final Set<int> _opening = {};

  static const _typeChoices = <String, String>{
    '': 'All types',
    'exam': 'Exam',
    'fee': 'Fee',
    'attendance': 'Attendance',
    'result': 'Result',
    'leave': 'Leave',
    'timetable': 'Timetable',
    'assignment': 'Assignment',
    'emergency': 'Emergency',
    'event': 'Event',
    'general': 'General',
  };

  static const _priorityChoices = <String, String>{
    '': 'All priority',
    'urgent': 'Urgent',
    'high': 'High',
    'medium': 'Medium',
    'low': 'Low',
  };

  @override
  Widget build(BuildContext context) {
    final state = ref.watch(notificationListProvider);
    final notifier = ref.read(notificationListProvider.notifier);
    return Scaffold(
      appBar: AppBar(
        title: const Text('Notifications'),
        actions: [
          IconButton(
            tooltip: 'Mark all read',
            icon: const Icon(Icons.done_all_outlined),
            onPressed: () async {
              final messenger = ScaffoldMessenger.of(context);
              try {
                await notifier.markAllRead();
              } on ApiException catch (e) {
                messenger.showSnackBar(SnackBar(content: Text(e.message)));
              }
            },
          ),
        ],
      ),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(12, 8, 12, 4),
            child: FilterChips<bool>(
              choices: const {false: 'All', true: 'Unread'},
              selected: notifier.unreadOnly,
              onSelected: (v) => notifier.setUnreadOnly(v),
            ),
          ),
          Padding(
            padding: const EdgeInsets.fromLTRB(12, 4, 12, 0),
            child: FilterBar(
              children: [
                DropdownButtonFormField<String>(
                  initialValue: _type,
                  isExpanded: true,
                  items: [
                    for (final e in _typeChoices.entries)
                      DropdownMenuItem(value: e.key, child: Text(e.value)),
                  ],
                  onChanged: (v) => setState(() => _type = v ?? ''),
                  decoration: const InputDecoration(labelText: 'Type'),
                ),
                DropdownButtonFormField<String>(
                  initialValue: _priority,
                  isExpanded: true,
                  items: [
                    for (final e in _priorityChoices.entries)
                      DropdownMenuItem(value: e.key, child: Text(e.value)),
                  ],
                  onChanged: (v) => setState(() => _priority = v ?? ''),
                  decoration: const InputDecoration(labelText: 'Priority'),
                ),
              ],
            ),
          ),
          Expanded(
            child: RefreshIndicator(
              onRefresh: notifier.refresh,
              child: state.when(
                skipLoadingOnRefresh: true,
                loading: () => const Center(child: CircularProgressIndicator()),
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
                  if (_type.isNotEmpty) {
                    items = items.where((n) => n.type == _type).toList();
                  }
                  if (_priority.isNotEmpty) {
                    items = items.where((n) => n.priority == _priority).toList();
                  }
                  final hasFilters = _type.isNotEmpty || _priority.isNotEmpty;
                  final filtered = hasFilters && page.items.isNotEmpty;
                  if (items.isEmpty) {
                    return ListView(
                      children: [
                        const SizedBox(height: 120),
                        EmptyView(
                          icon: Icons.notifications_none_outlined,
                          message: filtered
                              ? 'No notifications match this filter.'
                              : 'No notifications here yet. You are all caught up.',
                        ),
                      ],
                    );
                  }
                  return ListView.separated(
                    itemCount: items.length + (page.hasMore ? 1 : 0),
                    separatorBuilder: (_, _) => const SizedBox(height: 8),
                    padding: const EdgeInsets.all(12),
                    itemBuilder: (context, index) {
                      if (index >= items.length) {
                        // Tail spinner while the next page loads.
                        notifier.loadMore();
                        return const Padding(
                          padding: EdgeInsets.all(16),
                          child: Center(child: CircularProgressIndicator()),
                        );
                      }
                      final n = items[index];
                      return _NotificationCard(
                        item: n,
                        onTap: () => _openDetail(n),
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

  Future<void> _openAttachment(NotificationItem n) async {
    setState(() => _opening.add(n.id));
    try {
      await ref.read(notificationRepositoryProvider).openAttachment(n);
    } on ApiException catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(SnackBar(content: Text(e.message)));
    } finally {
      if (mounted) setState(() => _opening.remove(n.id));
    }
  }

  Future<void> _openDetail(NotificationItem n) async {
    if (!n.isRead) {
      try {
        await ref.read(notificationListProvider.notifier).markRead(n.id);
      } on ApiException {
        // Best-effort — still show the message.
      }
    }
    if (mounted) {
      await showModalBottomSheet<void>(
        context: context,
        showDragHandle: true,
        builder: (_) => SingleChildScrollView(
          padding: const EdgeInsets.fromLTRB(20, 0, 20, 28),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Expanded(
                    child: Text(
                      n.title,
                      style: Theme.of(context).textTheme.titleMedium?.copyWith(
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                  ),
                  StatusChip(status: n.priority),
                ],
              ),
              const SizedBox(height: 4),
              Text(
                n.sentByName,
                style: Theme.of(context).textTheme.bodySmall?.copyWith(
                  color: Theme.of(context).colorScheme.onSurfaceVariant,
                ),
              ),
              const SizedBox(height: 12),
              Text(
                n.message,
                style: Theme.of(context).textTheme.bodyMedium,
              ),
              if (n.attachment != null && n.attachment!.isNotEmpty) ...[
                const SizedBox(height: 12),
                InkWell(
                  onTap: _opening.contains(n.id)
                      ? null
                      : () => _openAttachment(n),
                  borderRadius: BorderRadius.circular(6),
                  child: Padding(
                    padding: const EdgeInsets.only(bottom: 4),
                    child: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        if (_opening.contains(n.id))
                          const SizedBox(
                            width: 14,
                            height: 14,
                            child: CircularProgressIndicator(strokeWidth: 2),
                          )
                        else
                          Icon(
                            Icons.attach_file,
                            size: 16,
                            color: Theme.of(context).colorScheme.primary,
                          ),
                        const SizedBox(width: 4),
                        Text(
                          _opening.contains(n.id)
                              ? 'Opening…'
                              : 'Open attached document',
                          style: Theme.of(context).textTheme.bodySmall
                              ?.copyWith(
                                color: Theme.of(context).colorScheme.primary,
                                fontWeight: FontWeight.w600,
                              ),
                        ),
                      ],
                    ),
                  ),
                ),
              ],
              const SizedBox(height: 16),
              Align(
                alignment: Alignment.centerRight,
                child: Text(
                  Fmt.date(n.sentAt),
                  style: Theme.of(context).textTheme.bodySmall?.copyWith(
                    color: Theme.of(context).colorScheme.onSurfaceVariant,
                  ),
                ),
              ),
            ],
          ),
        ),
      );
    }
  }
}

/// Inbox row card.
class _NotificationCard extends StatelessWidget {
  const _NotificationCard({required this.item, required this.onTap});

  final NotificationItem item;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final cs = theme.colorScheme;
    final ac = context.appColors;
    return Card(
      margin: EdgeInsets.zero,
      child: InkWell(
        borderRadius: BorderRadius.circular(14),
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Stack(
                alignment: Alignment.topRight,
                children: [
                  Container(
                    width: 38,
                    height: 38,
                    decoration: BoxDecoration(
                      color: priorityTint(
                        item.priority,
                        cs,
                        ac,
                      ).withValues(alpha: 0.12),
                      shape: BoxShape.circle,
                    ),
                    child: Icon(
                      iconForType(item.type),
                      size: 20,
                      color: priorityTint(item.priority, cs, ac),
                    ),
                  ),
                  if (!item.isRead)
                    Container(
                      width: 10,
                      height: 10,
                      decoration: BoxDecoration(
                        color: cs.primary,
                        shape: BoxShape.circle,
                      ),
                    ),
                ],
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      item.title,
                      style: theme.textTheme.titleSmall?.copyWith(
                        fontWeight: item.isRead
                            ? FontWeight.w500
                            : FontWeight.w700,
                      ),
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                    ),
                    const SizedBox(height: 2),
                    Text(
                      item.message,
                      style: theme.textTheme.bodySmall?.copyWith(
                        color: cs.onSurfaceVariant,
                      ),
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                    ),
                    const SizedBox(height: 4),
                    Text(
                      Fmt.date(item.sentAt),
                      style: theme.textTheme.bodySmall?.copyWith(
                        color: cs.outline,
                      ),
                    ),
                  ],
                ),
              ),
              if (item.attachment != null && item.attachment!.isNotEmpty)
                Padding(
                  padding: const EdgeInsets.only(left: 6, top: 2),
                  child: Icon(
                    Icons.attach_file,
                    size: 16,
                    color: cs.outline,
                  ),
                ),
            ],
          ),
        ),
      ),
    );
  }
}

/// Icon for a notification type (`exam`, `fee`, `attendance`, ...).
IconData iconForType(String type) {
  switch (type) {
    case 'exam':
      return Icons.quiz_outlined;
    case 'fee':
      return Icons.payments_outlined;
    case 'attendance':
      return Icons.fact_check_outlined;
    case 'result':
      return Icons.emoji_events_outlined;
    case 'leave':
      return Icons.beach_access_outlined;
    case 'timetable':
      return Icons.calendar_month_outlined;
    case 'assignment':
      return Icons.assignment_outlined;
    case 'emergency':
      return Icons.warning_amber_outlined;
    case 'event':
      return Icons.event_outlined;
    default:
      return Icons.campaign_outlined;
  }
}

/// Tint for a priority string.
Color priorityTint(String priority, ColorScheme cs, AppThemeColors ac) {
  switch (priority) {
    case 'urgent':
      return cs.error;
    case 'high':
      return ac.warning;
    case 'low':
      return cs.outline;
    default:
      return cs.primary;
  }
}
