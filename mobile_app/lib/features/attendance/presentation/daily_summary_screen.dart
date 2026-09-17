import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_exception.dart';
import '../../../core/widgets/common.dart';
import '../../../core/utils/formatters.dart';
import '../../../theme/app_theme.dart';
import '../../academic/data/academic_repository.dart';
import '../data/attendance_repository.dart';
import 'scope_filters.dart';

/// Faculty "Daily attendance summary" — per-student attendance for one
/// date (`/attendance/daily-summary/`), with an optional month grid
/// (`/attendance/monthly-report/`), scoped to the faculty's sections and
/// filtered by academic year → program → section.
class DailySummaryScreen extends ConsumerStatefulWidget {
  const DailySummaryScreen({super.key});

  @override
  ConsumerState<DailySummaryScreen> createState() => _DailySummaryScreenState();
}

class _DailySummaryScreenState extends ConsumerState<DailySummaryScreen> {
  DateTime _date = DateTime.now();
  int _month = DateTime.now().month;
  int _calendarYear = DateTime.now().year;
  int? _sectionId;
  int? _programId;
  int? _academicYearId;
  bool _monthly = false;
  List<DailySummaryRow> _rows = const [];
  MonthlyReport? _report;
  String _query = '';
  bool _loading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  /// Resolves the year filter: explicit selection wins; otherwise the
  /// chosen section's own year, then the first allocation (so sections
  /// living under a non-current year aren't missed).
  int? _effectiveAcademicYear(List<AllocatedSection> sections) {
    if (_academicYearId != null) return _academicYearId;
    AllocatedSection? chosen;
    for (final s in sections) {
      if (s.id == _sectionId) chosen = s;
    }
    return (chosen ?? (sections.isEmpty ? null : sections.first))
        ?.academicYearId;
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final sections = await ref.read(allocatedSectionsProvider.future);
      final ayId = _effectiveAcademicYear(sections);
      final repo = ref.read(attendanceRepositoryProvider);
      if (_monthly) {
        final report = await repo.monthlyReport(
          month: _month,
          year: _calendarYear,
          sectionId: _sectionId,
          programId: _programId,
          academicYearId: ayId,
        );
        if (!mounted) return;
        setState(() {
          _report = report;
          _rows = const [];
          _loading = false;
        });
      } else {
        final rows = await repo.dailySummary(
          date: _date,
          sectionId: _sectionId,
          programId: _programId,
          academicYearId: ayId,
        );
        if (!mounted) return;
        setState(() {
          _rows = rows;
          _report = null;
          _loading = false;
        });
      }
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _error = e.message;
        _loading = false;
      });
    }
  }

  void _setYear(int? id) {
    _academicYearId = id;
    _programId = null;
    _sectionId = null;
    _load();
  }

  void _setProgram(int? id) {
    _programId = id;
    _sectionId = null;
    _load();
  }

  void _setSection(int? id) {
    _sectionId = id;
    _load();
  }

  Future<void> _pickDate() async {
    final picked = await showDatePicker(
      context: context,
      initialDate: _date,
      firstDate: DateTime(2020),
      lastDate: DateTime.now(),
    );
    if (picked == null) return;
    setState(() => _date = picked);
    _load();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Daily attendance summary')),
      body: RefreshIndicator(
        onRefresh: () => _load(),
        child: ListView(
          padding: const EdgeInsets.all(12),
          children: [
            SegmentedButton<bool>(
              segments: const [
                ButtonSegment(
                  value: false,
                  label: Text('Daily'),
                  icon: Icon(Icons.today_outlined),
                ),
                ButtonSegment(
                  value: true,
                  label: Text('Monthly'),
                  icon: Icon(Icons.calendar_month_outlined),
                ),
              ],
              selected: {_monthly},
              onSelectionChanged: (sel) {
                setState(() => _monthly = sel.first);
                _load();
              },
            ),
            const SizedBox(height: 12),
            ScopeFilters(
              academicYearId: _academicYearId,
              programId: _programId,
              sectionId: _sectionId,
              onAcademicYearChanged: _setYear,
              onProgramChanged: _setProgram,
              onSectionChanged: _setSection,
              label: _monthly ? 'Month & scope' : 'Scope',
              extraChildren: _monthly
                  ? [
                      DropdownButtonFormField<int>(
                        initialValue: _month,
                        isExpanded: true,
                        decoration: const InputDecoration(
                          labelText: 'Month',
                          border: OutlineInputBorder(),
                        ),
                        items: [
                          for (var m = 1; m <= 12; m++)
                            DropdownMenuItem<int>(
                              value: m,
                              child: Text(_monthNames[m - 1]),
                            ),
                        ],
                        onChanged: (v) {
                          if (v == null) return;
                          setState(() => _month = v);
                          _load();
                        },
                      ),
                      DropdownButtonFormField<int>(
                        initialValue: _calendarYear,
                        isExpanded: true,
                        decoration: const InputDecoration(
                          labelText: 'Year',
                          border: OutlineInputBorder(),
                        ),
                        items: [
                          for (final y in [
                            for (var y = DateTime.now().year - 2;
                                y <= DateTime.now().year;
                                y++)
                              y,
                          ])
                            DropdownMenuItem<int>(value: y, child: Text('$y')),
                        ],
                        onChanged: (v) {
                          if (v == null) return;
                          setState(() => _calendarYear = v);
                          _load();
                        },
                      ),
                    ]
                  : [
                      FilterField(
                        label: 'Date',
                        text: Fmt.dateFull(_date),
                        onTap: _pickDate,
                      ),
                    ],
            ),
            const SizedBox(height: 12),
            Padding(
              padding: const EdgeInsets.fromLTRB(12, 4, 12, 4),
              child: TextField(
                decoration: const InputDecoration(
                  isDense: true,
                  hintText: 'Search students...',
                  prefixIcon: Icon(Icons.search, size: 20),
                  border: OutlineInputBorder(),
                ),
                onChanged: (v) => setState(() => _query = v),
              ),
            ),
            if (_loading)
              const InlineSkeleton(height: 180)
            else if (_error != null)
              ErrorRetryView(message: _error, onRetry: _load)
            else if (_monthly)
              _MonthlyView(
                report: _query.isEmpty
                    ? _report
                    : _report?.copyFiltered(
                        (r) =>
                            r.name.toLowerCase().contains(
                              _query.toLowerCase(),
                            ),
                      ),
              )
            else
              _DailyView(
                rows: _query.isEmpty
                    ? _rows
                    : _rows
                          .where(
                            (r) =>
                                r.name.toLowerCase().contains(
                                  _query.toLowerCase(),
                                ) ||
                                r.rollNumber.toLowerCase().contains(
                                  _query.toLowerCase(),
                                ),
                          )
                          .toList(),
              ),
          ],
        ),
      ),
    );
  }

  static const _monthNames = [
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
}

/// Daily view: stat card + per-student roster with status chips.
class _DailyView extends StatelessWidget {
  const _DailyView({required this.rows});

  final List<DailySummaryRow> rows;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final ac = context.appColors;
    final present = rows.where((r) => r.dailyStatus == 'present').length;
    final absent = rows.where((r) => r.dailyStatus == 'absent').length;
    final leave = rows.where((r) {
      final s = r.dailyStatus;
      return s != 'present' && s != 'absent';
    }).length;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        SectionHeader(title: '${rows.length} students'),
        if (rows.isEmpty)
          const InlineEmpty(
            icon: Icons.event_busy_outlined,
            message: 'No attendance marked for this date yet.',
          )
        else ...[
          Card(
            margin: EdgeInsets.zero,
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
              child: Row(
                mainAxisAlignment: MainAxisAlignment.spaceAround,
                children: [
                  _Stat(
                    label: 'Present',
                    value: present,
                    color: theme.colorScheme.primary,
                  ),
                  _Stat(
                    label: 'Absent',
                    value: absent,
                    color: theme.colorScheme.error,
                  ),
                  _Stat(
                    label: 'Other',
                    value: leave,
                    color: ac.warning,
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 8),
          Card(
            margin: EdgeInsets.zero,
            child: Column(
              children: [
                for (final (i, r) in rows.indexed) ...[
                  if (i > 0) const Divider(height: 1),
                  ListTile(
                    title: Text(r.name),
                    subtitle: Text(
                      [
                        if (r.rollNumber.isNotEmpty) r.rollNumber,
                        if (r.sectionName.isNotEmpty) r.sectionName,
                        '${r.overallPercentage.toStringAsFixed(0)}% overall',
                      ].join(' · '),
                    ),
                    trailing: StatusChip(status: r.dailyStatus),
                  ),
                ],
              ],
            ),
          ),
        ],
      ],
    );
  }
}

/// Monthly view: a day-wise grid (one row per student, one column per day)
/// with a P/A/L/… legend above it.
class _MonthlyView extends StatelessWidget {
  const _MonthlyView({this.report});

  final MonthlyReport? report;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final ac = context.appColors;
    final report = this.report;
    if (report == null || report.rows.isEmpty) {
      return const InlineEmpty(
        icon: Icons.event_busy_outlined,
        message: 'No students found for this month.',
      );
    }

    final present = report.rows.fold<int>(0, (sum, r) => sum + r.present);
    final absent = report.rows.fold<int>(0, (sum, r) => sum + r.absent);
    final leave = report.rows.fold<int>(0, (sum, r) => sum + r.leave);
    final marked = present + absent + leave;
    final pct =
        marked > 0 ? (present / marked * 100).toStringAsFixed(1) : '0.0';

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Card(
          margin: EdgeInsets.zero,
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
            child: Row(
              mainAxisAlignment: MainAxisAlignment.spaceAround,
              children: [
                _Stat(
                  label: 'Present',
                  value: present,
                  color: theme.colorScheme.primary,
                ),
                _Stat(
                  label: 'Absent',
                  value: absent,
                  color: theme.colorScheme.error,
                ),
                _Stat(
                  label: 'Leave',
                  value: leave,
                  color: ac.warning,
                ),
                _Stat(label: '%', value: pct, color: theme.colorScheme.tertiary),
              ],
            ),
          ),
        ),
        const SizedBox(height: 8),
        SectionHeader(title: '${report.monthName} ${report.year}'),
        Card(
          margin: EdgeInsets.zero,
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
            child: Wrap(
              spacing: 12,
              runSpacing: 4,
              children: [
                _LegendItem(
                  symbol: 'P',
                  label: 'Present',
                  color: ac.success,
                ),
                _LegendItem(symbol: 'A', label: 'Absent', color: ac.danger),
                _LegendItem(symbol: 'L', label: 'Leave', color: ac.warning),
                _LegendItem(
                  symbol: 'M',
                  label: 'Medical',
                  color: ac.info,
                ),
                const _LegendItem(symbol: '-', label: 'Not marked'),
              ],
            ),
          ),
        ),
        const SizedBox(height: 8),
        _MonthlyGrid(report: report),
      ],
    );
  }
}

class _MonthlyGrid extends StatelessWidget {
  const _MonthlyGrid({required this.report});

  final MonthlyReport report;

  static const _dayCellWidth = 34.0;
  static const _nameCellWidth = 160.0;
  static const _totalCellWidth = 64.0;

  String _cell(String status) {
    switch (status) {
      case 'present':
        return 'P';
      case 'absent':
        return 'A';
      case 'leave':
        return 'L';
      case 'medical_leave':
        return 'M';
      case 'late':
        return 'T';
      default:
        return '-';
    }
  }

  Color? _cellColor(String status, AppThemeColors ac) {
    switch (status) {
      case 'present':
        return ac.success.withValues(alpha: 0.16);
      case 'absent':
        return ac.danger.withValues(alpha: 0.16);
      case 'leave':
        return ac.warning.withValues(alpha: 0.16);
      case 'medical_leave':
        return ac.info.withValues(alpha: 0.16);
      case 'late':
        return ac.accentGradient.first.withValues(alpha: 0.16);
      default:
        return Colors.grey.withValues(alpha: 0.12);
    }
  }

  Color _contentColor(String status, ColorScheme cs, AppThemeColors ac) {
    switch (status) {
      case 'present':
        return ac.success;
      case 'absent':
        return ac.danger;
      case 'leave':
        return ac.warning;
      case 'medical_leave':
        return ac.info;
      case 'late':
        return ac.accentGradient.first;
      default:
        return cs.onSurfaceVariant;
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final cs = theme.colorScheme;
    final ac = context.appColors;
    final days = report.days;

    Widget cell(String text, {String? status, double? width}) {
      final w = width ?? _dayCellWidth;
      return SizedBox(
        width: w,
        child: Center(
          child: status == null
              ? Text(text, style: theme.textTheme.labelSmall)
              : Container(
                  alignment: Alignment.center,
                  width: 24,
                  height: 24,
                  decoration: BoxDecoration(
                    color: _cellColor(status, ac),
                    borderRadius: BorderRadius.circular(6),
                  ),
                  child: Text(
                    text,
                    style: theme.textTheme.labelSmall?.copyWith(
                      fontWeight: FontWeight.w700,
                      color: _contentColor(status, cs, ac),
                    ),
                  ),
                ),
        ),
      );
    }

    return Card(
      margin: EdgeInsets.zero,
      child: SingleChildScrollView(
        scrollDirection: Axis.horizontal,
        padding: const EdgeInsets.all(8),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            // Header row.
            Row(
              children: [
                cell('Student', width: _nameCellWidth),
                for (final d in days) cell('$d'),
                cell('Total', width: _totalCellWidth),
              ],
            ),
            const Divider(height: 1),
            for (final r in report.rows)
              Row(
                children: [
                  SizedBox(
                    width: _nameCellWidth,
                    child: Padding(
                      padding: const EdgeInsets.symmetric(vertical: 3),
                      child: Text(
                        r.name,
                        overflow: TextOverflow.ellipsis,
                        style: theme.textTheme.bodySmall,
                      ),
                    ),
                  ),
                  for (final d in days)
                    cell(
                      _cell(
                        r.byDate[
                                '${report.year}-${report.month.toString().padLeft(2, '0')}-${d.toString().padLeft(2, '0')}'
                            ] ??
                            'not_marked',
                      ),
                      status:
                          r.byDate[
                                  '${report.year}-${report.month.toString().padLeft(2, '0')}-${d.toString().padLeft(2, '0')}'
                              ] ??
                              'not_marked',
                    ),
                  cell(
                    '${r.present}/${r.totalClasses}',
                    width: _totalCellWidth,
                  ),
                ],
              ),
          ],
        ),
      ),
    );
  }
}

class _LegendItem extends StatelessWidget {
  const _LegendItem({
    required this.symbol,
    required this.label,
    this.color,
  });

  final String symbol;
  final String label;
  final Color? color;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Container(
          width: 16,
          height: 16,
          alignment: Alignment.center,
          decoration: BoxDecoration(
            color: color?.withValues(alpha: 0.16),
            borderRadius: BorderRadius.circular(4),
          ),
          child: Text(
            symbol,
            style: theme.textTheme.labelSmall?.copyWith(
              fontWeight: FontWeight.w700,
              color: color,
            ),
          ),
        ),
        const SizedBox(width: 4),
        Text(label, style: theme.textTheme.labelSmall),
      ],
    );
  }
}

class _Stat extends StatelessWidget {
  const _Stat({
    required this.label,
    required this.value,
    required this.color,
  });

  final String label;
  final Object value;
  final Color color;

  @override
  Widget build(BuildContext context) {
    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        Text(
          '$value',
          style: Theme.of(context).textTheme.titleLarge?.copyWith(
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