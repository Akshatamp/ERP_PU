import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_exception.dart';
import '../../../core/widgets/common.dart';
import '../../../theme/app_theme.dart';
import '../../auth/presentation/auth_controller.dart';
import '../data/attendance_repository.dart';

/// Student month-wise attendance calendar.
class AttendanceMonthScreen extends ConsumerStatefulWidget {
  const AttendanceMonthScreen({super.key});

  @override
  ConsumerState<AttendanceMonthScreen> createState() =>
      _AttendanceMonthScreenState();
}

class _AttendanceMonthScreenState extends ConsumerState<AttendanceMonthScreen> {
  late DateTime _month;
  Map<DateTime, String> _cells = {};
  bool _loading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    final now = DateTime.now();
    _month = DateTime(now.year, now.month);
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    final user = ref.read(authUserProvider);
    final pk = user?.studentProfile?.id;
    if (pk == null) {
      setState(() {
        _loading = false;
        _error = 'No student profile found.';
      });
      return;
    }
    try {
      final data = await ref
          .read(attendanceRepositoryProvider)
          .monthWise(studentIdPk: pk, month: _month.month, year: _month.year);
      if (!mounted) return;
      setState(() {
        _cells = data;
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

  Future<void> _shift(int months) async {
    setState(() => _month = DateTime(_month.year, _month.month + months));
    await _load();
  }

  Future<void> _pickMonth() async {
    final picked = await showDatePicker(
      context: context,
      initialDate: DateTime(_month.year, _month.month),
      firstDate: DateTime(_month.year - 2, DateTime.january),
      lastDate: DateTime.now().add(const Duration(days: 1)),
      helpText: 'Pick a month',
    );
    if (picked == null) return;
    setState(() => _month = DateTime(picked.year, picked.month));
    await _load();
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final hasData = _cells.isNotEmpty;
    return Scaffold(
      appBar: AppBar(title: const Text('Attendance calendar')),
      body: Column(
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              IconButton(
                onPressed: () => _shift(-1),
                icon: const Icon(Icons.chevron_left),
              ),
              InkWell(
                onTap: _pickMonth,
                borderRadius: BorderRadius.circular(8),
                child: Padding(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 10,
                    vertical: 6,
                  ),
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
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
              IconButton(
                onPressed: () => _shift(1),
                icon: const Icon(Icons.chevron_right),
              ),
            ],
          ),
          if (hasData)
            _SummaryStrip(cells: _cells)
          else if (!_loading && _error == null)
            Padding(
              padding: const EdgeInsets.fromLTRB(32, 8, 32, 0),
              child: Text(
                'No attendance recorded for this month.',
                style: theme.textTheme.bodySmall?.copyWith(
                  color: theme.colorScheme.onSurfaceVariant,
                ),
              ),
            ),
          if (_loading)
            const Expanded(child: Center(child: CircularProgressIndicator()))
          else if (_error != null)
            Expanded(
              child: ErrorRetryView(message: _error, onRetry: _load),
            )
          else
            Expanded(
              child: GridView(
                padding: const EdgeInsets.all(12),
                gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
                  crossAxisCount: 7,
                ),
                children: [
                  for (final wd in _weekdayLabels)
                    Center(
                      child: Text(
                        wd,
                        style: theme.textTheme.labelSmall?.copyWith(
                          color: theme.colorScheme.onSurfaceVariant,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                    ),
                  for (var i = 0; i < _leadingBlanks; i++)
                    const SizedBox.shrink(),
                  for (final e in _days.entries)
                    _DayCell(day: e.key, status: _cells[_monthKey(e.value)]),
                ],
              ),
            ),
        ],
      ),
    );
  }

  Map<int, DateTime> get _days {
    final out = <int, DateTime>{};
    final daysInMonth = DateTime(_month.year, _month.month + 1, 0).day;
    for (var d = 1; d <= daysInMonth; d++) {
      out[d] = DateTime(_month.year, _month.month, d);
    }
    return out;
  }

  int get _leadingBlanks {
    // Monday-first grid; DateTime.weekday: Mon=1..Sun=7.
    return DateTime(_month.year, _month.month, 1).weekday - 1;
  }

  DateTime _monthKey(DateTime d) => DateTime(d.year, d.month, d.day);

  static const _monthNames = [
    '',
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
  static const _weekdayLabels = ['M', 'T', 'W', 'T', 'F', 'S', 'S'];
}

/// Month summary strip: overall % plus present / absent / late / leave
/// counts computed from the loaded month grid.
class _SummaryStrip extends StatelessWidget {
  const _SummaryStrip({required this.cells});

  final Map<DateTime, String> cells;

  @override
  Widget build(BuildContext context) {
    final ac = context.appColors;
    var present = 0, absent = 0, late = 0, leave = 0;
    for (final s in cells.values) {
      switch (s) {
        case 'present':
          present++;
        case 'absent':
          absent++;
        case 'late':
          late++;
        case 'leave':
        case 'medical_leave':
          leave++;
      }
    }
    final total = cells.length;
    final pct = total == 0 ? null : present / total * 100;
    return Padding(
      padding: const EdgeInsets.fromLTRB(12, 0, 12, 8),
      child: Card(
        margin: EdgeInsets.zero,
        child: Padding(
          padding: const EdgeInsets.all(12),
          child: Row(
            children: [
              PercentRing(percent: pct, size: 62, stroke: 7),
              const SizedBox(width: 14),
              Expanded(
                child: Row(
                  children: [
                    _Stat(label: 'Present', value: '$present', color: ac.success),
                    _Stat(label: 'Absent', value: '$absent', color: ac.danger),
                    _Stat(label: 'Late', value: '$late', color: ac.warning),
                    _Stat(label: 'Leave', value: '$leave', color: ac.info),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _Stat extends StatelessWidget {
  const _Stat({required this.label, required this.value, required this.color});

  final String label;
  final String value;
  final Color color;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Expanded(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(
            value,
            style: theme.textTheme.titleMedium?.copyWith(
              fontWeight: FontWeight.w800,
              color: color,
            ),
          ),
          const SizedBox(height: 2),
          Text(
            label,
            style: theme.textTheme.labelSmall?.copyWith(
              color: theme.colorScheme.onSurfaceVariant,
            ),
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
          ),
        ],
      ),
    );
  }
}

/// One date cell in the calendar.
class _DayCell extends StatelessWidget {
  const _DayCell({required this.day, this.status});

  final int day;
  final String? status;

  Color? _tint(AppThemeColors ac) {
    switch (status) {
      case 'present':
        return ac.success.withValues(alpha: 0.2);
      case 'absent':
        return ac.danger.withValues(alpha: 0.2);
      case 'late':
        return ac.warning.withValues(alpha: 0.2);
      case 'leave':
      case 'medical_leave':
        return ac.info.withValues(alpha: 0.2);
      default:
        return null;
    }
  }

  @override
  Widget build(BuildContext context) {
    final ac = context.appColors;
    final tint = _tint(ac);
    return Center(
      child: Container(
        width: 36,
        height: 36,
        alignment: Alignment.center,
        decoration: BoxDecoration(
          color: tint,
          shape: BoxShape.circle,
          border: tint == null
              ? null
              : Border.all(color: tint.withValues(alpha: 0.8)),
        ),
        child: Text('$day'),
      ),
    );
  }
}
