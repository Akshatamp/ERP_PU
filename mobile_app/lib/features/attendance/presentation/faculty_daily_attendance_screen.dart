import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_exception.dart';
import '../../../core/widgets/common.dart';
import '../../../core/utils/formatters.dart';
import '../../../theme/app_theme.dart';
import '../data/attendance_repository.dart';

/// Faculty "My daily attendance": today's check-in plus this month's
/// history (`/attendance/faculty/daily-mark/` + `/daily-attendance/`).
class FacultyDailyAttendanceScreen extends ConsumerStatefulWidget {
  const FacultyDailyAttendanceScreen({super.key});

  @override
  ConsumerState<FacultyDailyAttendanceScreen> createState() =>
      _FacultyDailyAttendanceScreenState();
}

class _FacultyDailyAttendanceScreenState
    extends ConsumerState<FacultyDailyAttendanceScreen> {
  Map<String, dynamic>? _today;
  List<FacultyDailyRecord> _history = const [];
  bool _loading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final repo = ref.read(attendanceRepositoryProvider);
      final now = DateTime.now();
      final today = await repo.facultyDailyStatus();
      final history = await repo.facultyDailyHistory(
        from: DateTime(now.year, now.month, 1),
        to: now,
      );
      if (!mounted) return;
      setState(() {
        _today = today;
        _history = history;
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

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final ac = context.appColors;
    final marked = _today == null || _today!['status'] == 'not_marked';
    final status = marked ? 'not_marked' : '${_today!['status']}';

    return Scaffold(
      appBar: AppBar(title: const Text('My daily attendance')),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : _error != null
          ? ErrorRetryView(
              message: _error,
              isNetworkError: true,
              onRetry: _load,
            )
          : RefreshIndicator(
              onRefresh: _load,
              child: ListView(
                padding: const EdgeInsets.all(12),
                children: [
                  Card(
                    margin: EdgeInsets.zero,
                    child: Padding(
                      padding: const EdgeInsets.all(14),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Row(
                            children: [
                              Icon(
                                marked ? Icons.login : Icons.check_circle,
                                color: marked
                                    ? theme.colorScheme.primary
                                    : ac.success,
                              ),
                              const SizedBox(width: 12),
                              Expanded(
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Text(
                                      marked
                                          ? 'You have not checked in today'
                                          : 'Checked in — $status',
                                      style: theme.textTheme.titleSmall,
                                    ),
                                    Text(
                                      'Your check-in status for today',
                                      style: theme.textTheme.bodySmall
                                          ?.copyWith(
                                            color: theme
                                                .colorScheme
                                                .onSurfaceVariant,
                                          ),
                                    ),
                                  ],
                                ),
                              ),
                            ],
                          ),
                          if (!marked &&
                              (_today!['time_in'] != null ||
                                  _today!['time_out'] != null)) ...[
                            const SizedBox(height: 8),
                            InfoRow(
                              label: 'In / Out',
                              value: [
                                _today!['time_in']?.toString(),
                                _today!['time_out']?.toString(),
                              ].whereType<String>().join(' – '),
                            ),
                          ],
                        ],
                      ),
                    ),
                  ),
                  SectionHeader(title: 'This month'),
                  if (_history.isEmpty)
                    const InlineEmpty(
                      icon: Icons.event_busy_outlined,
                      message: 'No records this month.',
                    )
                  else
                    Card(
                      margin: EdgeInsets.zero,
                      child: Column(
                        children: [
                          for (final (i, r) in _history.indexed) ...[
                            if (i > 0) const Divider(height: 1),
                            ListTile(
                              title: Text(
                                Fmt.dateFull(
                                  DateTime.tryParse(r.date) ?? DateTime.now(),
                                ),
                              ),
                              trailing: StatusChip(status: r.status),
                            ),
                          ],
                        ],
                      ),
                    ),
                ],
              ),
            ),
    );
  }
}
