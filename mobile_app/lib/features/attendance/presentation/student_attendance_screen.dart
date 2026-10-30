import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';

import '../../../core/network/api_exception.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/widgets/common.dart';
import '../../../theme/app_theme.dart';
import '../../auth/presentation/auth_controller.dart';
import '../data/attendance_repository.dart';
import 'monthly_attendance_view.dart';

final _studentDailyAttendanceProvider =
    FutureProvider.family<List<DailySummaryRow>, DateTime>((ref, date) {
      return ref
          .watch(attendanceRepositoryProvider)
          .dailySummary(date: date);
    });

final _studentMonthlyAttendanceProvider = FutureProvider.family<
  Map<DateTime, String>,
  ({int studentId, int month, int year})
>((ref, period) {
  return ref
      .watch(attendanceRepositoryProvider)
      .monthWise(
        studentIdPk: period.studentId,
        month: period.month,
        year: period.year,
      );
});

/// Student attendance: one subject-wise card plus one "Daily attendance
/// summary" card with Daily / Monthly views (like the faculty summary).
class StudentAttendanceScreen extends ConsumerStatefulWidget {
  const StudentAttendanceScreen({super.key});

  @override
  ConsumerState<StudentAttendanceScreen> createState() =>
      _StudentAttendanceScreenState();
}

class _StudentAttendanceScreenState
    extends ConsumerState<StudentAttendanceScreen> {
  DateTime _date = DateUtils.dateOnly(DateTime.now());
  DateTime _month = DateTime(DateTime.now().year, DateTime.now().month);
  bool _monthly = false;

  @override
  Widget build(BuildContext context) {
    final summary = ref.watch(studentAttendanceSummaryProvider);
    final profileId = ref.watch(authUserProvider)?.studentProfile?.id;
    final studentId = profileId == null || profileId <= 0 ? null : profileId;
    final period = studentId == null
        ? null
        : (studentId: studentId, month: _month.month, year: _month.year);

    return Scaffold(
      appBar: AppBar(title: const Text('My attendance')),
      body: RefreshIndicator(
        onRefresh: () async {
          ref.invalidate(studentAttendanceSummaryProvider);
          ref.invalidate(_studentDailyAttendanceProvider(_date));
          if (period != null) {
            ref.invalidate(_studentMonthlyAttendanceProvider(period));
          }
        },
        child: summary.when(
          skipLoadingOnRefresh: true,
          loading: () => const Center(child: CircularProgressIndicator()),
          error: (e, _) => ListView(
            children: [
              const SizedBox(height: 80),
              ErrorRetryView.fromException(
                ApiException.from(e),
                onRetry: () async =>
                    ref.invalidate(studentAttendanceSummaryProvider),
              ),
            ],
          ),
          data: (s) => ListView(
            padding: const EdgeInsets.all(12),
            children: [
              SectionHeader(title: 'Attendance (subject-wise)'),
              Card(
                margin: EdgeInsets.zero,
                child: Padding(
                  padding: const EdgeInsets.all(14),
                  child: Column(
                    children: [
                      _OverallRow(summary: s),
                      if (s.subjects.isNotEmpty) ...[
                        const SizedBox(height: 14),
                        const Divider(height: 1),
                        const SizedBox(height: 6),
                        for (final subject in s.subjects)
                          AttendanceBar(
                            label: '${subject.code} · ${subject.name}',
                            present: subject.presentCount,
                            total: subject.totalClasses,
                            subtitle: subject.percentage == null
                                ? null
                                : Fmt.percent(subject.percentage),
                          ),
                      ],
                    ],
                  ),
                ),
              ),
              const SizedBox(height: 16),
              SectionHeader(title: 'Daily attendance summary'),
              Card(
                margin: EdgeInsets.zero,
                child: Padding(
                  padding: const EdgeInsets.all(14),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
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
                        },
                      ),
                      const SizedBox(height: 12),
                      if (_monthly)
                        _MonthlyAttendanceCard(
                          month: _month,
                          period: period,
                          onPrevious: () => _shiftMonth(-1),
                          onNext: _isCurrentMonth ? null : () => _shiftMonth(1),
                          onPickMonth: _pickMonth,
                          summary: period == null
                              ? null
                              : ref.watch(
                                  _studentMonthlyAttendanceProvider(period),
                                ),
                          onRetry: period == null
                              ? null
                              : () => ref.invalidate(
                                  _studentMonthlyAttendanceProvider(period),
                                ),
                        )
                      else
                        _DailyAttendanceCard(
                          date: _date,
                          onPickDate: _pickDate,
                          onShiftDate: _shiftDate,
                          summary: ref.watch(
                            _studentDailyAttendanceProvider(_date),
                          ),
                          onRetry: () => ref.invalidate(
                            _studentDailyAttendanceProvider(_date),
                          ),
                        ),
                    ],
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  bool get _isCurrentMonth {
    final now = DateTime.now();
    return _month.year == now.year && _month.month == now.month;
  }

  Future<void> _pickDate() async {
    final picked = await showDatePicker(
      context: context,
      initialDate: _date,
      firstDate: DateTime(2020),
      lastDate: DateUtils.dateOnly(DateTime.now()),
    );
    if (picked != null) setState(() => _date = DateUtils.dateOnly(picked));
  }

  Future<void> _pickMonth() async {
    final picked = await showDatePicker(
      context: context,
      initialDate: _month,
      firstDate: DateTime(2020),
      lastDate: DateUtils.dateOnly(DateTime.now()),
      helpText: 'Pick a month',
    );
    if (picked != null) {
      setState(() => _month = DateTime(picked.year, picked.month));
    }
  }

  void _shiftMonth(int offset) {
    final next = DateTime(_month.year, _month.month + offset);
    final now = DateTime.now();
    final current = DateTime(now.year, now.month);
    if (next.isBefore(DateTime(2020)) || next.isAfter(current)) return;
    setState(() => _month = next);
  }

  void _shiftDate(int offset) {
    final next = DateUtils.dateOnly(_date.add(Duration(days: offset)));
    if (next.isAfter(DateUtils.dateOnly(DateTime.now())) ||
        next.isBefore(DateTime(2020))) {
      return;
    }
    setState(() => _date = next);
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

class _OverallRow extends StatelessWidget {
  const _OverallRow({required this.summary});

  final StudentAttendanceSummary summary;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final ac = context.appColors;
    final pct = summary.overallPercentage;
    return Row(
      children: [
        PercentRing(percent: pct),
        const SizedBox(width: 18),
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                summary.studentName,
                style: theme.textTheme.titleMedium?.copyWith(
                  fontWeight: FontWeight.w700,
                ),
              ),
              Text(
                summary.studentId,
                style: theme.textTheme.bodySmall?.copyWith(
                  color: theme.colorScheme.onSurfaceVariant,
                ),
              ),
              const SizedBox(height: 6),
              Text(
                pct >= 75
                    ? 'Above the 75% requirement'
                    : 'Below the 75% requirement',
                style: theme.textTheme.bodySmall?.copyWith(
                  color: pct >= 75
                      ? ac.success
                      : theme.colorScheme.error,
                  fontWeight: FontWeight.w600,
                ),
              ),
            ],
          ),
        ),
      ],
    );
  }
}

class _DailyAttendanceCard extends StatelessWidget {
  const _DailyAttendanceCard({
    required this.date,
    required this.onPickDate,
    required this.onShiftDate,
    required this.summary,
    required this.onRetry,
  });

  final DateTime date;
  final VoidCallback onPickDate;
  final ValueChanged<int> onShiftDate;
  final AsyncValue<List<DailySummaryRow>> summary;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            IconButton(
              onPressed: () => onShiftDate(-1),
              tooltip: 'Previous day',
              icon: const Icon(Icons.chevron_left),
            ),
            Expanded(
              child: OutlinedButton.icon(
                onPressed: onPickDate,
                icon: const Icon(Icons.calendar_today_outlined),
                label: Text(Fmt.dateFull(date)),
              ),
            ),
            IconButton(
              onPressed: DateUtils.isSameDay(date, DateTime.now())
                  ? null
                  : () => onShiftDate(1),
              tooltip: 'Next day',
              icon: const Icon(Icons.chevron_right),
            ),
          ],
        ),
        const SizedBox(height: 8),
        summary.when(
          skipLoadingOnRefresh: true,
          loading: () => const InlineSkeleton(height: 100),
          error: (e, _) => ErrorRetryView.fromException(
            ApiException.from(e),
            onRetry: () async => onRetry(),
          ),
          data: (rows) => _StudentDailySummary(rows: rows),
        ),
      ],
    );
  }
}

class _StudentDailySummary extends StatelessWidget {
  const _StudentDailySummary({required this.rows});

  final List<DailySummaryRow> rows;

  @override
  Widget build(BuildContext context) {
    if (rows.isEmpty) {
      return const InlineEmpty(
        icon: Icons.event_busy_outlined,
        message: 'No attendance marked for this date.',
      );
    }

    final present = rows.where((row) => row.dailyStatus == 'present').length;
    final absent = rows.where((row) => row.dailyStatus == 'absent').length;
    final leave = rows
        .where(
          (row) =>
              row.dailyStatus == 'leave' ||
              row.dailyStatus == 'medical_leave' ||
              row.dailyStatus == 'late',
        )
        .length;
    final notMarked = rows
        .where((row) => row.dailyStatus == 'not_marked')
        .length;
    final marked = present + absent + leave;
    final percentage = marked == 0 ? 0.0 : present / marked * 100;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Wrap(
          spacing: 8,
          runSpacing: 8,
          children: [
            _DayStat(label: 'Total', value: '${rows.length}'),
            _DayStat(label: 'Present', value: '$present'),
            _DayStat(label: 'Absent', value: '$absent'),
            _DayStat(label: 'On leave', value: '$leave'),
            _DayStat(label: 'Not marked', value: '$notMarked'),
            _DayStat(
              label: 'Day attendance',
              value: '${percentage.toStringAsFixed(1)}%',
            ),
          ],
        ),
        const SizedBox(height: 10),
        Card(
          margin: EdgeInsets.zero,
          child: Column(
            children: [
              for (final row in rows)
                ListTile(
                  title: Text(row.name),
                  subtitle: Text(
                    [
                      if (row.studentId.isNotEmpty) row.studentId,
                      if (row.rollNumber.isNotEmpty) row.rollNumber,
                      if (row.sectionName.isNotEmpty) row.sectionName,
                      if (row.programName.isNotEmpty) row.programName,
                      '${Fmt.percent(row.overallPercentage)} overall '
                          '(${row.overallPresent}/${row.overallTotalClasses})',
                    ].join(' · '),
                  ),
                  trailing: StatusChip(status: row.dailyStatus),
                ),
            ],
          ),
        ),
      ],
    );
  }
}

class _DayStat extends StatelessWidget {
  const _DayStat({required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: 92,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            value,
            style: Theme.of(
              context,
            ).textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700),
          ),
          Text(
            label,
            style: Theme.of(context).textTheme.labelSmall?.copyWith(
              color: Theme.of(context).colorScheme.onSurfaceVariant,
            ),
          ),
        ],
      ),
    );
  }
}

class _MonthlyAttendanceCard extends StatelessWidget {
  const _MonthlyAttendanceCard({
    required this.month,
    required this.period,
    required this.onPrevious,
    required this.onNext,
    required this.onPickMonth,
    required this.summary,
    required this.onRetry,
  });

  final DateTime month;
  final ({int studentId, int month, int year})? period;
  final VoidCallback onPrevious;
  final VoidCallback? onNext;
  final VoidCallback onPickMonth;
  final AsyncValue<Map<DateTime, String>>? summary;
  final VoidCallback? onRetry;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            IconButton(
              onPressed: onPrevious,
              tooltip: 'Previous month',
              icon: const Icon(Icons.chevron_left),
            ),
            Expanded(
              child: InkWell(
                onTap: onPickMonth,
                borderRadius: BorderRadius.circular(8),
                child: Padding(
                  padding: const EdgeInsets.symmetric(vertical: 8),
                  child: Row(
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      Text(
                        DateFormat('MMMM yyyy').format(month),
                        style: Theme.of(context).textTheme.titleMedium,
                      ),
                      const SizedBox(width: 6),
                      const Icon(Icons.calendar_month_outlined, size: 18),
                    ],
                  ),
                ),
              ),
            ),
            IconButton(
              onPressed: onNext,
              tooltip: 'Next month',
              icon: const Icon(Icons.chevron_right),
            ),
          ],
        ),
        if (period == null || summary == null)
          const InlineEmpty(
            icon: Icons.person_outline,
            message: 'No student profile is linked to this account.',
          )
        else
          summary!.when(
            skipLoadingOnRefresh: true,
            loading: () => const InlineSkeleton(height: 100),
            error: (e, _) => ErrorRetryView.fromException(
              ApiException.from(e),
              onRetry: () async => onRetry!(),
            ),
            data: (days) => _MonthlyAttendanceContent(
              days: days,
              month: month.month,
              year: month.year,
            ),
          ),
      ],
    );
  }
}

class _MonthlyAttendanceContent extends StatelessWidget {
  const _MonthlyAttendanceContent({
    required this.days,
    required this.month,
    required this.year,
  });

  final Map<DateTime, String> days;
  final int month;
  final int year;

  @override
  Widget build(BuildContext context) {
    final records = days.entries
        .where((entry) => entry.value != 'not_marked')
        .toList();

    if (records.isEmpty) {
      return const InlineEmpty(
        icon: Icons.event_busy_outlined,
        message: 'No attendance recorded for this month.',
      );
    }

    final daysInMonth = DateTime(year, month + 1, 0).day;
    final byDate = <String, String>{
      for (final entry in records)
        '$year-${month.toString().padLeft(2, '0')}-${entry.key.day.toString().padLeft(2, '0')}':
            entry.value,
    };
    final present = records.where((e) => e.value == 'present').length;
    final absent = records.where((e) => e.value == 'absent').length;
    final leave = records
        .where((e) => e.value == 'leave' || e.value == 'medical_leave')
        .length;
    final late = records.where((e) => e.value == 'late').length;

    return MonthlyAttendanceView(
      report: MonthlyReport(
        year: year,
        month: month,
        monthName: _StudentAttendanceScreenState._monthNames[month - 1],
        days: List.generate(daysInMonth, (i) => i + 1),
        rows: [
          MonthlyReportRow(
            id: 0,
            studentId: '',
            rollNumber: '',
            name: 'My attendance',
            sectionName: '',
            programName: '',
            byDate: byDate,
            totalClasses: records.length,
            present: present,
            absent: absent,
            leave: leave + late,
            percentage: present / records.length * 100,
          ),
        ],
      ),
    );
  }
}