import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_exception.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/widgets/common.dart';
import '../../../theme/app_theme.dart';
import '../data/attendance_repository.dart';

/// Student daily attendance status for one date. The endpoint self-scopes to
/// the caller, so this screen queries without section filters and shows the
/// single returned row.
class StudentDailySummaryScreen extends ConsumerStatefulWidget {
  const StudentDailySummaryScreen({super.key});

  @override
  ConsumerState<StudentDailySummaryScreen> createState() =>
      _StudentDailySummaryScreenState();
}

class _StudentDailySummaryScreenState
    extends ConsumerState<StudentDailySummaryScreen> {
  DateTime _date = DateTime.now();

  @override
  Widget build(BuildContext context) {
    final summary = ref.watch(_dailyProvider);
    return Scaffold(
      appBar: AppBar(title: const Text('Daily attendance')),
      body: RefreshIndicator(
        onRefresh: () async => ref.invalidate(_dailyProvider),
        child: summary.when(
          skipLoadingOnRefresh: true,
          loading: () => const Center(child: CircularProgressIndicator()),
          error: (e, _) => ListView(
            children: [
              const SizedBox(height: 80),
              ErrorRetryView.fromException(
                ApiException.from(e),
                onRetry: () async => ref.invalidate(_dailyProvider),
              ),
            ],
          ),
          data: (rows) {
            final row = rows.isEmpty ? null : rows.first;
            return ListView(
              padding: const EdgeInsets.all(12),
              children: [
                FilterBar(
                  label: 'Date',
                  children: [
                    FilterField(
                      label: 'Date',
                      text: Fmt.dateFull(_date),
                      onTap: _pickDate,
                    ),
                  ],
                ),
                const SizedBox(height: 16),
                if (row == null)
                  const Card(
                    margin: EdgeInsets.zero,
                    child: Padding(
                      padding: EdgeInsets.all(20),
                      child: Row(
                        children: [
                          Icon(Icons.event_busy_outlined),
                          SizedBox(width: 12),
                          Expanded(
                            child: Text(
                              'No attendance marked for this date yet.',
                            ),
                          ),
                        ],
                      ),
                    ),
                  )
                else
                  _StudentDayCard(row: row),
              ],
            );
          },
        ),
      ),
    );
  }

  late final _dailyProvider = FutureProvider<List<DailySummaryRow>>((
    ref,
  ) => ref.watch(attendanceRepositoryProvider).dailySummary(date: _date));

  Future<void> _pickDate() async {
    final picked = await showDatePicker(
      context: context,
      initialDate: _date,
      firstDate: DateTime(2020),
      lastDate: DateTime.now(),
    );
    if (picked == null) return;
    setState(() => _date = picked);
    ref.invalidate(_dailyProvider);
  }
}

/// Status card: name, roll, section, daily status + overall percentage.
class _StudentDayCard extends StatelessWidget {
  const _StudentDayCard({required this.row});

  final DailySummaryRow row;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final ac = context.appColors;
    return Card(
      margin: EdgeInsets.zero,
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    row.name,
                    style: theme.textTheme.titleMedium?.copyWith(
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ),
                StatusChip(status: row.dailyStatus),
              ],
            ),
            const SizedBox(height: 4),
            Text(
              [
                if (row.studentId.isNotEmpty) row.studentId,
                if (row.rollNumber.isNotEmpty) row.rollNumber,
                if (row.sectionName.isNotEmpty) row.sectionName,
              ].join(' · '),
              style: theme.textTheme.bodySmall?.copyWith(
                color: theme.colorScheme.onSurfaceVariant,
              ),
            ),
            const SizedBox(height: 14),
            PercentRing(
              percent: row.overallPercentage,
              size: 84,
              stroke: 8,
            ),
            const SizedBox(height: 10),
            Text(
              row.overallPercentage >= 75
                  ? 'Above the 75% attendance requirement'
                  : 'Below the 75% attendance requirement',
              style: theme.textTheme.bodySmall?.copyWith(
                color: row.overallPercentage >= 75
                    ? ac.success
                    : theme.colorScheme.error,
                fontWeight: FontWeight.w600,
              ),
            ),
          ],
        ),
      ),
    );
  }
}