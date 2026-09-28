import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/network/api_exception.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/widgets/common.dart';
import '../../../theme/app_theme.dart';
import '../data/attendance_repository.dart';

/// Student attendance: overall %, per-subject bars, counts.
class StudentAttendanceScreen extends ConsumerWidget {
  const StudentAttendanceScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final summary = ref.watch(studentAttendanceSummaryProvider);
    final ac = context.appColors;
    return Scaffold(
      appBar: AppBar(title: const Text('My attendance')),
      body: RefreshIndicator(
        onRefresh: () async => ref.invalidate(studentAttendanceSummaryProvider),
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
              Card(
                child: Padding(
                  padding: const EdgeInsets.all(16),
                  child: Row(
                    children: [
                      PercentRing(percent: s.overallPercentage),
                      const SizedBox(width: 18),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              s.studentName,
                              style: Theme.of(context).textTheme.titleMedium
                                  ?.copyWith(fontWeight: FontWeight.w700),
                            ),
                            Text(
                              s.studentId,
                              style: Theme.of(context).textTheme.bodySmall
                                  ?.copyWith(
                                    color: Theme.of(
                                      context,
                                    ).colorScheme.onSurfaceVariant,
                                  ),
                            ),
                            const SizedBox(height: 6),
                            Text(
                              s.overallPercentage >= 75
                                  ? 'Above the 75% requirement'
                                  : 'Below the 75% requirement',
                              style: Theme.of(context).textTheme.bodySmall
                                  ?.copyWith(
                                    color: s.overallPercentage >= 75
                                        ? ac.success
                                        : Theme.of(context).colorScheme.error,
                                    fontWeight: FontWeight.w600,
                                  ),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
              ),
              SectionHeader(title: 'Subject-wise'),
              Card(
                child: Padding(
                  padding: const EdgeInsets.all(14),
                  child: Column(
                    children: [
                      if (s.subjects.isEmpty)
                        const InlineEmpty(
                          icon: Icons.fact_check_outlined,
                          message: 'No attendance recorded yet.',
                        )
                      else
                        for (final sub in s.subjects) ...[
                          AttendanceBar(
                            label: '${sub.code} · ${sub.name}',
                            present: sub.presentCount,
                            total: sub.totalClasses,
                            subtitle: sub.percentage == null
                                ? null
                                : Fmt.percent(sub.percentage),
                          ),
                        ],
                    ],
                  ),
                ),
              ),
              SectionHeader(title: 'Reports'),
              Card(
                child: ListTile(
                  leading: const Icon(Icons.calendar_month_outlined),
                  title: const Text('Month-wise calendar'),
                  trailing: const Icon(Icons.chevron_right),
                  onTap: () => context.push('/student/attendance/month'),
                ),
              ),
              const SizedBox(height: 10),
              Card(
                child: ListTile(
                  leading: const Icon(Icons.today_outlined),
                  title: const Text("Today's attendance"),
                  subtitle: const Text(
                    'Your daily status for any date',
                  ),
                  trailing: const Icon(Icons.chevron_right),
                  onTap: () => context.push('/student/attendance/daily'),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
