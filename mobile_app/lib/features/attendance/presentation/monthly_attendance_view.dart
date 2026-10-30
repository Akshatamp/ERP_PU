import 'package:flutter/material.dart';

import '../../../core/widgets/common.dart';
import '../../../theme/app_theme.dart';
import '../data/attendance_repository.dart';

/// Shared monthly attendance day-grid used by both the faculty "Daily
/// attendance summary" screen and the student attendance screen — one row
/// per student, one column per day, P/A/L/M/T/- cells plus a legend.
class MonthlyAttendanceView extends StatelessWidget {
  const MonthlyAttendanceView({super.key, this.report});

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
    final pct = marked > 0 ? (present / marked * 100).toStringAsFixed(1) : '0.0';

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
                AttendanceStat(
                  label: 'Present',
                  value: present,
                  color: theme.colorScheme.primary,
                ),
                AttendanceStat(
                  label: 'Absent',
                  value: absent,
                  color: theme.colorScheme.error,
                ),
                AttendanceStat(
                  label: 'Leave',
                  value: leave,
                  color: ac.warning,
                ),
                AttendanceStat(
                  label: '%',
                  value: pct,
                  color: theme.colorScheme.tertiary,
                ),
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
                MonthlyLegendItem(
                  symbol: 'P',
                  label: 'Present',
                  color: ac.success,
                ),
                MonthlyLegendItem(symbol: 'A', label: 'Absent', color: ac.danger),
                MonthlyLegendItem(symbol: 'L', label: 'Late', color: ac.warning),
                MonthlyLegendItem(symbol: 'LV', label: 'Leave', color: ac.warning),
                MonthlyLegendItem(
                  symbol: 'ML',
                  label: 'Medical',
                  color: ac.info,
                ),
                const MonthlyLegendItem(symbol: '-', label: 'Not marked'),
              ],
            ),
          ),
        ),
        const SizedBox(height: 8),
        MonthlyAttendanceGrid(report: report),
      ],
    );
  }
}

class MonthlyAttendanceGrid extends StatelessWidget {
  const MonthlyAttendanceGrid({super.key, required this.report});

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
      case 'late':
        return 'L';
      case 'leave':
        return 'LV';
      case 'medical_leave':
        return 'ML';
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

class MonthlyLegendItem extends StatelessWidget {
  const MonthlyLegendItem({
    super.key,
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

class AttendanceStat extends StatelessWidget {
  const AttendanceStat({
    super.key,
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