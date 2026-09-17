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
  String _sectionFilter = '';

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
          // Faculty can filter the merged week by section (from their
          // allocations in the by-faculty view) or view everything.
          final allCells = [
            for (final d in days) ...d.cells,
          ];
          final sections = <String>{};
          if (widget.isFaculty) {
            for (final c in allCells) {
              final s = c.person?.trim() ?? '';
              if (s.isNotEmpty) sections.add(s);
            }
          }
          var visible = days;
          if (_sectionFilter.isNotEmpty) {
            visible = [
              for (final d in days)
                TimetableDay(
                  code: d.code,
                  cells: d.cells
                      .where((c) => c.person == _sectionFilter)
                      .toList(),
                ),
            ];
          }
          final hasAny = visible.any((d) => d.cells.isNotEmpty);
          if (!hasAny) {
            return const EmptyView(
              icon: Icons.calendar_month_outlined,
              message: 'No timetable has been published for you yet.',
            );
          }
          // Default to today's tab — the index is updated directly on the
          // first build (existing data, no setState during build).
          final todayCode = TimetableDay.codeForWeekday(DateTime.now().weekday);
          final todayIdx = visible.indexWhere((d) => d.code == todayCode);
          if (todayIdx >= 0 && _dayIndex == 0 && todayIdx != 0) {
            _dayIndex = todayIdx;
          }
          final day = visible[_dayIndex.clamp(0, visible.length - 1)];
          return Column(
            children: [
              if (widget.isFaculty && sections.length > 1)
                Padding(
                  padding: const EdgeInsets.fromLTRB(12, 8, 12, 4),
                  child: DropdownButtonFormField<String>(
                    initialValue: _sectionFilter,
                    isExpanded: true,
                    decoration: const InputDecoration(
                      labelText: 'Section',
                      border: OutlineInputBorder(),
                    ),
                    items: [
                      const DropdownMenuItem(
                        value: '',
                        child: Text('All sections'),
                      ),
                      for (final s in sections)
                        DropdownMenuItem(value: s, child: Text(s)),
                    ],
                    onChanged: (v) => setState(() => _sectionFilter = v ?? ''),
                  ),
                ),
              SizedBox(
                height: 48,
                child: ListView(
                  scrollDirection: Axis.horizontal,
                  padding: const EdgeInsets.symmetric(horizontal: 12),
                  children: [
                    for (var i = 0; i < visible.length; i++)
                      Padding(
                        padding: const EdgeInsets.only(right: 8),
                        child: ChoiceChip(
                          label: Text(visible[i].label),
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
