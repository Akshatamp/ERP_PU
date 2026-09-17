import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_exception.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/widgets/common.dart';
import '../../../theme/app_theme.dart';
import '../data/attendance_repository.dart';

/// Faculty "My attendance summary" — a Daily (per-day list) / Monthly (grid)
/// toggle over the faculty's own check-ins. Monthly uses
/// `/attendance/faculty-monthly-report/`, Daily uses
/// `/attendance/faculty/daily-attendance/`.
class FacultyMySummaryScreen extends ConsumerStatefulWidget {
  const FacultyMySummaryScreen({super.key});

  @override
  ConsumerState<FacultyMySummaryScreen> createState() =>
      _FacultyMySummaryScreenState();
}

const _monthNames = [
  'January',
  'February',
  'March',
  'April',
  'May',
  'June',
  'July',
  'August',
  'September',
  'October',
  'November',
  'December',
];

class _FacultyMySummaryScreenState
    extends ConsumerState<FacultyMySummaryScreen> {
  late DateTime _month;

  List<FacultyMonthlyRow> _rows = const [];
  List<FacultyDailyRecord> _daily = const [];
  bool _monthly = true;
  bool _loading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    _month = DateTime(DateTime.now().year, DateTime.now().month);
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final repo = ref.read(attendanceRepositoryProvider);
      final rowsFuture = repo.facultyMonthlyReport(
        month: _month.month,
        year: _month.year,
      );
      final first = DateTime(_month.year, _month.month, 1);
      final lastDay = DateTime(_month.year, _month.month + 1, 0).day;
      final now = DateTime.now();
      var to = DateTime(_month.year, _month.month, lastDay);
      if (to.isAfter(now)) to = now;
      final daily = await repo.facultyDailyHistory(from: first, to: to);
      final rows = await rowsFuture;
      if (!mounted) return;
      setState(() {
        _rows = rows;
        _daily = daily;
        _loading = false;
      });
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _error = e.message;
        _loading = false;
      });
    }
  }

  void _shiftMonth(int delta) {
    setState(() {
      _month = DateTime(_month.year, _month.month + delta);
    });
    _load();
  }

  Future<void> _pickMonth() async {
    final picked = await showDatePicker(
      context: context,
      initialDate: DateTime(_month.year, _month.month),
      firstDate: DateTime(_month.year - 5, DateTime.january),
      lastDate: DateTime.now().add(const Duration(days: 1)),
      helpText: 'Pick a month',
    );
    if (picked == null) return;
    setState(() => _month = DateTime(picked.year, picked.month));
    _load();
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final ac = context.appColors;
    final row = _rows.isEmpty ? null : _rows.first;
    final now = DateTime.now();
    final daysInMonth = DateTime(_month.year, _month.month + 1, 0).day;
    final firstWeekday = DateTime(_month.year, _month.month, 1).weekday;

    // Monthly totals come from the report row; daily totals are counted
    // straight from the day records so both views show the same numbers
    // even when one source is unavailable.
    final mPresent = row?.countStatus(['present']) ?? 0;
    final mAbsent = row?.countStatus(['absent']) ?? 0;
    final mLeave =
        row?.countStatus(['leave', 'late', 'on_leave', 'half_day']) ?? 0;
    final mTotal = mPresent + mAbsent + mLeave;
    final mPct = mTotal == 0 ? null : (mPresent / mTotal * 100).clamp(0.0, 100.0);

    final dPresent = _daily.where((d) => d.status == 'present').length;
    final dAbsent = _daily.where((d) => d.status == 'absent').length;
    final dLeave = _daily
        .where(
          (d) =>
              d.status == 'leave' ||
              d.status == 'late' ||
              d.status == 'on_leave' ||
              d.status == 'half_day',
        )
        .length;
    final dTotal = dPresent + dAbsent + dLeave;
    final dPct = dTotal == 0 ? null : (dPresent / dTotal * 100).clamp(0.0, 100.0);

    final present = _monthly ? mPresent : dPresent;
    final absent = _monthly ? mAbsent : dAbsent;
    final leave = _monthly ? mLeave : dLeave;
    final pct = _monthly ? mPct : dPct;

    return Scaffold(
      appBar: AppBar(title: const Text('My attendance summary')),
      body: _loading && _rows.isEmpty && _daily.isEmpty
          ? const Center(child: CircularProgressIndicator())
          : _error != null
          ? ErrorRetryView(message: _error, onRetry: _load)
          : ListView(
              padding: const EdgeInsets.all(12),
              children: [
                Row(
                  children: [
                    IconButton(
                      onPressed: () => _shiftMonth(-1),
                      icon: const Icon(Icons.chevron_left),
                    ),
                    Expanded(
                      child: InkWell(
                        onTap: _pickMonth,
                        borderRadius: BorderRadius.circular(8),
                        child: Padding(
                          padding: const EdgeInsets.symmetric(vertical: 6),
                          child: Row(
                            mainAxisAlignment: MainAxisAlignment.center,
                            children: [
                              Text(
                                '${_monthNames[_month.month - 1]} ${_month.year}',
                                style: theme.textTheme.titleMedium,
                              ),
                              const SizedBox(width: 6),
                              Icon(
                                Icons.calendar_month_outlined,
                                size: 18,
                                color: theme.colorScheme.primary,
                              ),
                            ],
                          ),
                        ),
                      ),
                    ),
                    IconButton(
                      onPressed: () => _shiftMonth(1),
                      icon: const Icon(Icons.chevron_right),
                    ),
                  ],
                ),
                Padding(
                  padding: const EdgeInsets.only(top: 4, bottom: 8),
                  child: SegmentedButton<bool>(
                    segments: const [
                      ButtonSegment(
                        value: true,
                        label: Text('Monthly'),
                        icon: Icon(Icons.grid_view_outlined),
                      ),
                      ButtonSegment(
                        value: false,
                        label: Text('Daily'),
                        icon: Icon(Icons.view_list_outlined),
                      ),
                    ],
                    selected: {_monthly},
                    onSelectionChanged: (s) =>
                        setState(() => _monthly = s.first),
                  ),
                ),
                if (_monthly) ...[
                  SectionHeader(title: 'Month grid'),
                  _MonthGrid(
                    year: _month.year,
                    month: _month.month,
                    daysInMonth: daysInMonth,
                    firstWeekday: firstWeekday,
                    statuses: row?.byDate ?? const {},
                    isFuture: (d) =>
                        DateTime(_month.year, _month.month, d).isAfter(now),
                  ),
                ] else ...[
                  SectionHeader(title: 'Daily check-ins'),
                  if (_daily.isEmpty)
                    const InlineEmpty(
                      icon: Icons.view_timeline_outlined,
                      message: 'No check-ins recorded for this month.',
                    )
                  else
                    Card(
                      margin: EdgeInsets.zero,
                      child: Column(
                        children: [
                          for (final r in [..._daily]
                            ..sort(
                              (a, b) => b.date.compareTo(a.date),
                            ))
                            ListTile(
                              dense: true,
                              leading: const Icon(
                                Icons.calendar_today_outlined,
                                size: 20,
                              ),
                              title: Text(Fmt.date(r.date)),
                              trailing: StatusChip(status: r.status),
                            ),
                        ],
                      ),
                    ),
                ],
                SectionHeader(title: 'Totals'),
                Card(
                  margin: EdgeInsets.zero,
                  child: Padding(
                    padding: const EdgeInsets.all(14),
                    child: Row(
                      mainAxisAlignment: MainAxisAlignment.spaceAround,
                      children: [
                        _SummaryStat(
                          label: 'Present',
                          value: '$present',
                          color: ac.success,
                        ),
                        _SummaryStat(
                          label: 'Absent',
                          value: '$absent',
                          color: theme.colorScheme.error,
                        ),
                        _SummaryStat(
                          label: 'Leave',
                          value: '$leave',
                          color: ac.warning,
                        ),
                        _SummaryStat(
                          label: 'Overall',
                          value: pct == null
                              ? '—'
                              : '${pct.toStringAsFixed(0)}%',
                          color: theme.colorScheme.primary,
                        ),
                      ],
                    ),
                  ),
                ),
              ],
            ),
    );
  }
}

/// One labeled colored number in the totals row.
class _SummaryStat extends StatelessWidget {
  const _SummaryStat({
    required this.label,
    required this.value,
    required this.color,
  });

  final String label;
  final String value;
  final Color color;

  @override
  Widget build(BuildContext context) {
    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        Text(
          value,
          style: Theme.of(context).textTheme.titleMedium?.copyWith(
            fontWeight: FontWeight.w700,
            color: color,
          ),
        ),
        Text(
          label,
          style: Theme.of(context).textTheme.labelSmall?.copyWith(
            color: Theme.of(context).colorScheme.onSurfaceVariant,
          ),
        ),
      ],
    );
  }
}

/// The 7-column month calendar of daily check-in statuses.
class _MonthGrid extends StatelessWidget {
  const _MonthGrid({
    required this.year,
    required this.month,
    required this.daysInMonth,
    required this.firstWeekday,
    required this.statuses,
    required this.isFuture,
  });

  final int year;
  final int month;
  final int daysInMonth;
  final int firstWeekday;

  /// `'2026-09-01'` → status.
  final Map<String, String> statuses;
  final bool Function(int day) isFuture;

  Color _cellColor(BuildContext context, String? status, bool future) {
    final cs = Theme.of(context).colorScheme;
    final ac = context.appColors;
    if (future) return cs.surfaceContainerHighest.withValues(alpha: 0.4);
    switch (status?.toLowerCase()) {
      case 'present':
        return ac.success.withValues(alpha: 0.75);
      case 'absent':
        return cs.error.withValues(alpha: 0.75);
      case 'leave':
      case 'late':
      case 'on_leave':
      case 'half_day':
        return ac.warning.withValues(alpha: 0.75);
      case null:
      case 'not_marked':
      case '':
        return cs.surfaceContainerHighest;
      default:
        return cs.surfaceContainerHighest;
    }
  }

  @override
  Widget build(BuildContext context) {
    final cs = Theme.of(context).colorScheme;
    final weekdays = ['M', 'T', 'W', 'T', 'F', 'S', 'S'];

    return Card(
      margin: EdgeInsets.zero,
      child: Padding(
        padding: const EdgeInsets.all(10),
        child: Column(
          children: [
            Row(
              children: [
                for (final w in weekdays)
                  Expanded(
                    child: Text(
                      w,
                      textAlign: TextAlign.center,
                      style: Theme.of(context).textTheme.labelSmall?.copyWith(
                        color: cs.onSurfaceVariant,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                  ),
              ],
            ),
            const SizedBox(height: 6),
            GridView.builder(
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
                crossAxisCount: 7,
                mainAxisSpacing: 4,
                crossAxisSpacing: 4,
                childAspectRatio: 1,
              ),
              itemCount: firstWeekday - 1 + daysInMonth,
              itemBuilder: (context, i) {
                final leading = i - (firstWeekday - 1);
                if (leading < 0) return const SizedBox();
                final day = leading + 1;
                final key =
                    '$year-${month.toString().padLeft(2, '0')}-${day.toString().padLeft(2, '0')}';
                final status = statuses[key];
                final future = isFuture(day);
                return Container(
                  decoration: BoxDecoration(
                    color: _cellColor(context, status, future),
                    borderRadius: BorderRadius.circular(8),
                  ),
                  alignment: Alignment.center,
                  child: Text(
                    '$day',
                    style: Theme.of(context).textTheme.labelSmall?.copyWith(
                      color: future
                          ? cs.onSurfaceVariant.withValues(alpha: 0.5)
                          : cs.onSurface,
                      fontWeight: status != null && !future
                          ? FontWeight.w700
                          : FontWeight.w400,
                    ),
                  ),
                );
              },
            ),
          ],
        ),
      ),
    );
  }
}