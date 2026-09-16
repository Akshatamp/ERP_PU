import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_exception.dart';
import '../../../core/widgets/common.dart';
import '../data/timetable_repository.dart';

/// Weekly timetable with day tabs (student + faculty views).
class TimetableScreen extends ConsumerStatefulWidget {
  const TimetableScreen({super.key, required this.isFaculty});

  final bool isFaculty;

  @override
  ConsumerState<TimetableScreen> createState() => _TimetableScreenState();
}

class _TimetableScreenState extends ConsumerState<TimetableScreen> {
  int _dayIndex = 0;

  @override
  Widget build(BuildContext context) {
    final daysAsync = widget.isFaculty
        ? ref.watch(facultyTimetableProvider)
        : ref.watch(studentTimetableProvider);
    return Scaffold(
      appBar: AppBar(title: const Text('Timetable')),
      body: daysAsync.when(
        skipLoadingOnReload: true,
        skipLoadingOnRefresh: true,
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (e, _) => ErrorRetryView.fromException(
          ApiException.from(e),
          onRetry: () async => ref.invalidate(
            widget.isFaculty
                ? facultyTimetableProvider
                : studentTimetableProvider,
          ),
        ),
        data: (days) {
          final hasAny = days.any((d) => d.cells.isNotEmpty);
          if (!hasAny) {
            return const EmptyView(
              icon: Icons.calendar_month_outlined,
              message: 'No timetable has been published for you yet.',
            );
          }
          // Default to today's tab (direct assignment — this build continues
          // with the updated index; no setState during build).
          final todayCode = TimetableDay.codeForWeekday(DateTime.now().weekday);
          final todayIdx = days.indexWhere((d) => d.code == todayCode);
          if (todayIdx >= 0 && _dayIndex == 0 && todayIdx != 0) {
            _dayIndex = todayIdx;
          }
          final day = days[_dayIndex.clamp(0, days.length - 1)];
          return Column(
            children: [
              SizedBox(
                height: 48,
                child: ListView(
                  scrollDirection: Axis.horizontal,
                  padding: const EdgeInsets.symmetric(horizontal: 12),
                  children: [
                    for (var i = 0; i < days.length; i++)
                      Padding(
                        padding: const EdgeInsets.only(right: 8),
                        child: ChoiceChip(
                          label: Text(days[i].label),
                          selected: i == _dayIndex,
                          onSelected: (_) => setState(() => _dayIndex = i),
                        ),
                      ),
                  ],
                ),
              ),
              Expanded(
                child: day.cells.isEmpty
                    ? const EmptyView(
                        icon: Icons.weekend_outlined,
                        message: 'No classes this day.',
                      )
                    : _DayList(day: day),
              ),
            ],
          );
        },
      ),
    );
  }
}

/// One day's period cards.
class _DayList extends StatelessWidget {
  const _DayList({required this.day});

  final TimetableDay day;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return ListView(
      padding: const EdgeInsets.all(12),
      children: [
        for (final cell in day.cells)
          Card(
            margin: const EdgeInsets.only(bottom: 10),
            child: Padding(
              padding: const EdgeInsets.all(14),
              child: Row(
                children: [
                  SizedBox(
                    // Wide enough for `09:00-10:00` at labelMedium on one line.
                    width: 78,
                    child: Text(
                      cell.slot,
                      style: theme.textTheme.labelMedium?.copyWith(
                        fontWeight: FontWeight.w700,
                        color: theme.colorScheme.primary,
                      ),
                    ),
                  ),
                  const SizedBox(width: 4),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          cell.subject,
                          style: theme.textTheme.titleSmall?.copyWith(
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                        const SizedBox(height: 2),
                        Text(
                          [
                            if (cell.code != null && cell.code!.isNotEmpty)
                              cell.code,
                            if (cell.person != null && cell.person!.isNotEmpty)
                              cell.person,
                            if (cell.room != null && cell.room!.isNotEmpty)
                              cell.room,
                          ].join(' · '),
                          style: theme.textTheme.bodySmall?.copyWith(
                            color: theme.colorScheme.onSurfaceVariant,
                          ),
                          maxLines: 2,
                          overflow: TextOverflow.ellipsis,
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
          ),
      ],
    );
  }
}
