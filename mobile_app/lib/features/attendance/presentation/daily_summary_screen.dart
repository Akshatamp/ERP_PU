import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_exception.dart';
import '../../../core/widgets/common.dart';
import '../../../core/utils/formatters.dart';
import '../../../theme/app_theme.dart';
import '../../academic/data/academic_repository.dart';
import '../data/attendance_repository.dart';
import 'monthly_attendance_view.dart';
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
              MonthlyAttendanceView(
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
                  AttendanceStat(
                    label: 'Present',
                    value: present,
                    color: Theme.of(context).colorScheme.primary,
                  ),
                  AttendanceStat(
                    label: 'Absent',
                    value: absent,
                    color: Theme.of(context).colorScheme.error,
                  ),
                  AttendanceStat(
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