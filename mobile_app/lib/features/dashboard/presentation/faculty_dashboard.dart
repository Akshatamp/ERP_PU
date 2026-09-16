import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/network/api_exception.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/widgets/common.dart';
import '../../../theme/app_theme.dart';
import '../../academic/data/academic_repository.dart';
import '../../attendance/data/attendance_repository.dart';
import '../../auth/presentation/auth_controller.dart';
import '../../hr/data/hr_repository.dart';
import '../../timetable/data/timetable_repository.dart';
import '../data/dashboard_repository.dart';

/// Student leave requests awaiting the class teacher.
final pendingStudentLeavesProvider = FutureProvider<List<LeaveApplication>>((
  ref,
) {
  ref.keepAlive();
  return ref.watch(hrRepositoryProvider).pendingStudentLeaves();
});

/// HR leave applications awaiting the caller (empty for plain faculty).
final pendingHrApprovalsProvider = FutureProvider<List<LeaveApplication>>((
  ref,
) {
  ref.keepAlive();
  return ref.watch(hrRepositoryProvider).pendingApprovals();
});

/// Faculty home tab.
class FacultyDashboard extends ConsumerWidget {
  const FacultyDashboard({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final user = ref.watch(authUserProvider);
    final today = ref.watch(todayClassesProvider);
    final sections = ref.watch(allocatedSectionsProvider);
    final studentLeaves = ref.watch(pendingStudentLeavesProvider);
    final hrLeaves = ref.watch(pendingHrApprovalsProvider);
    final dash = ref.watch(facultyDashboardProvider);

    String greeting() {
      final h = DateTime.now().hour;
      if (h < 12) return 'Good morning';
      if (h < 17) return 'Good afternoon';
      return 'Good evening';
    }

    return Scaffold(
      appBar: AppBar(
        title: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              '${greeting()}, ${user?.firstName.isEmpty == false ? user!.firstName : user?.username ?? ''}',
            ),
            Text(
              Fmt.dateFull(DateTime.now()),
              style: Theme.of(context).textTheme.bodySmall?.copyWith(
                color: Theme.of(context).colorScheme.onSurfaceVariant,
              ),
            ),
          ],
        ),
      ),
      body: RefreshIndicator(
        onRefresh: () async {
          ref.invalidate(todayClassesProvider);
          ref.invalidate(allocatedSectionsProvider);
          ref.invalidate(pendingStudentLeavesProvider);
          ref.invalidate(pendingHrApprovalsProvider);
          ref.invalidate(facultyDashboardProvider);
        },
        child: ListView(
          // Always scrollable so the page remains draggable (and
          // pull-to-refresh works) even when the dashboard content fits
          // the screen on a large device or sparse data.
          physics: const AlwaysScrollableScrollPhysics(),
          padding: const EdgeInsets.all(12),
          children: [
            // Equal-height stat row (mirrors the student grid so both home
            // pages present the same card rhythm).
            GridView(
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              padding: EdgeInsets.zero,
              gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
                crossAxisCount: 2,
                mainAxisSpacing: 10,
                crossAxisSpacing: 10,
                mainAxisExtent: 140,
              ),
              children: [
                StatCard(
                  label: "Today's classes",
                  icon: Icons.co_present_outlined,
                  value: today.value == null ? '…' : '${today.value!.length}',
                  onTap: () => context.push('/faculty/classes'),
                ),
                StatCard(
                  label: 'Allocated sections',
                  icon: Icons.account_tree_outlined,
                  value: sections.value == null
                      ? '…'
                      : '${sections.value!.length}',
                  onTap: () => context.push('/faculty/classes'),
                ),
              ],
            ),
            _PendingTasks(dash: dash),
            SectionHeader(title: 'Self check-in'),
            const _SelfCheckIn(),
            _FacultyInfo(dash: dash),
            SectionHeader(title: 'Approvals'),
            _Approvals(studentLeaves: studentLeaves, hrLeaves: hrLeaves),
            SectionHeader(title: "Today's classes"),
            const _TodayClasses(),
            SectionHeader(title: 'Quick actions'),
            const _QuickActions(),
          ],
        ),
      ),
    );
  }
}

/// Pending task counters (web faculty dashboard stat cards).
class _PendingTasks extends StatelessWidget {
  const _PendingTasks({required this.dash});

  final AsyncValue<FacultyDashboardData> dash;

  @override
  Widget build(BuildContext context) {
    final d = dash.value;
    if (d == null) return const SizedBox.shrink();
    final hasPending = d.pendingAttendance != 0 ||
        d.pendingAssignmentsToCheck != 0 ||
        d.pendingMarksEntry != 0 ||
        d.pendingLeaves != 0;
    if (!hasPending) return const SizedBox.shrink();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const SectionHeader(title: 'Pending tasks'),
        Card(
          margin: EdgeInsets.zero,
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 14),
            child: Row(
              children: [
                _Counter(
                  label: 'Attendance',
                  value: d.pendingAttendance,
                  route: '/faculty/attendance',
                ),
                _Counter(
                  label: 'Assignments',
                  value: d.pendingAssignmentsToCheck,
                  route: '/faculty/assignments',
                ),
                _Counter(
                  label: 'Marks',
                  value: d.pendingMarksEntry,
                  route: '/faculty/exams',
                ),
                _Counter(
                  label: 'Leaves',
                  value: d.pendingLeaves,
                  route: '/faculty/approvals',
                ),
              ],
            ),
          ),
        ),
      ],
    );
  }
}

/// One pending-task counter tile inside [_PendingTasks].
class _Counter extends StatelessWidget {
  const _Counter({
    required this.label,
    required this.value,
    required this.route,
  });

  final String label;
  final int value;
  final String route;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Expanded(
      child: InkWell(
        onTap: () => context.push(route),
        borderRadius: BorderRadius.circular(10),
        child: Column(
          children: [
            Text(
              '$value',
              style: theme.textTheme.titleLarge?.copyWith(
                fontWeight: FontWeight.w700,
                color: theme.colorScheme.primary,
              ),
            ),
            const SizedBox(height: 2),
            Text(
              label,
              style: theme.textTheme.bodySmall?.copyWith(
                color: theme.colorScheme.onSurfaceVariant,
              ),
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
            ),
          ],
        ),
      ),
    );
  }
}

/// Faculty identity card (name / department / faculty ID) — mirrors the web
/// dashboard "Faculty Information" list.
class _FacultyInfo extends StatelessWidget {
  const _FacultyInfo({required this.dash});

  final AsyncValue<FacultyDashboardData> dash;

  @override
  Widget build(BuildContext context) {
    if (!dash.hasValue) return const SizedBox.shrink();
    final d = dash.requireValue;
    final rows = <(String, String)>[
      if (d.facultyName.isNotEmpty) ('Name', d.facultyName),
      if (d.department?.isNotEmpty ?? false) ('Department', d.department!),
      if (d.facultyId != 0) ('Faculty ID', '${d.facultyId}'),
    ];
    if (rows.isEmpty) return const SizedBox.shrink();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const SectionHeader(title: 'Faculty info'),
        Card(
          margin: EdgeInsets.zero,
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: Column(
              children: [
                for (final (label, value) in rows)
                  InfoRow(label: label, value: value),
              ],
            ),
          ),
        ),
      ],
    );
  }
}

/// Faculty self check-in card (today's own attendance).
class _SelfCheckIn extends ConsumerStatefulWidget {
  const _SelfCheckIn();

  @override
  ConsumerState<_SelfCheckIn> createState() => _SelfCheckInState();
}

class _SelfCheckInState extends ConsumerState<_SelfCheckIn> {
  Map<String, dynamic>? _status;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final s = await ref
          .read(attendanceRepositoryProvider)
          .facultyDailyStatus();
      if (mounted) setState(() => _status = s);
    } on ApiException {
      if (mounted) {
        setState(() => _status = {'status': 'not_marked'});
      }
    }
  }

  Future<void> _mark(String status) async {
    setState(() => _busy = true);
    try {
      final s = await ref
          .read(attendanceRepositoryProvider)
          .markFacultyDaily(status: status);
      if (mounted) setState(() => _status = s);
    } on ApiException catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(
          context,
        ).showSnackBar(SnackBar(content: Text(e.message)));
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final cs = theme.colorScheme;
    final ac = context.appColors;
    final marked = _status == null || _status!['status'] == 'not_marked';
    return Card(
      margin: EdgeInsets.zero,
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Row(
          children: [
            Icon(
              marked ? Icons.login : Icons.check_circle,
              color: marked ? cs.primary : ac.success,
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    marked
                        ? 'You have not checked in today'
                        : 'Checked in — ${_status!['status']}',
                    style: theme.textTheme.bodyMedium,
                  ),
                  Text(
                    'Mark your own attendance for today',
                    style: theme.textTheme.bodySmall?.copyWith(
                      color: cs.onSurfaceVariant,
                    ),
                  ),
                ],
              ),
            ),
            _busy
                ? const SizedBox(
                    width: 20,
                    height: 20,
                    child: CircularProgressIndicator(strokeWidth: 2),
                  )
                : FilledButton.tonal(
                    onPressed: marked ? () => _mark('present') : null,
                    child: Text(marked ? 'Check in' : 'Done'),
                  ),
          ],
        ),
      ),
    );
  }
}

/// Approval queue summary (student leaves + HR leaves).
class _Approvals extends ConsumerWidget {
  const _Approvals({required this.studentLeaves, required this.hrLeaves});

  final AsyncValue<List<LeaveApplication>> studentLeaves;
  final AsyncValue<List<LeaveApplication>> hrLeaves;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final nStudent = studentLeaves.value?.length ?? 0;
    final nHr = hrLeaves.value?.length ?? 0;
    return Card(
      margin: EdgeInsets.zero,
      child: Column(
        children: [
          ListTile(
            leading: const Icon(Icons.school_outlined),
            title: const Text('Student leave requests'),
            subtitle: Text('$nStudent pending'),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => context.push('/faculty/approvals'),
          ),
          const Divider(height: 1),
          ListTile(
            leading: const Icon(Icons.badge_outlined),
            title: const Text('Staff leave approvals'),
            subtitle: Text(nHr == 0 ? 'None awaiting you' : '$nHr pending'),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => context.push('/faculty/approvals'),
          ),
        ],
      ),
    );
  }
}

/// Faculty's today classes (compact horizontal cards).
class _TodayClasses extends ConsumerWidget {
  const _TodayClasses();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final today = ref.watch(todayClassesProvider);
    return today.when(
      loading: () => const InlineSkeleton(height: 96),
      error: (e, _) => const InlineError(),
      data: (cells) {
        if (cells.isEmpty) {
          return const InlineEmpty(
            icon: Icons.weekend_outlined,
            message: 'No classes today.',
          );
        }
        return SizedBox(
          height: 96,
          child: ListView.separated(
            scrollDirection: Axis.horizontal,
            itemCount: cells.length,
            separatorBuilder: (_, _) => const SizedBox(width: 10),
            itemBuilder: (context, i) {
              final c = cells[i];
              return SizedBox(
                width: 210,
                child: Card(
                  margin: EdgeInsets.zero,
                  child: InkWell(
                    borderRadius: BorderRadius.circular(14),
                    onTap: () => context.push('/faculty/attendance'),
                    child: Padding(
                      padding: const EdgeInsets.all(12),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            c.slot,
                            style: Theme.of(context).textTheme.labelMedium
                                ?.copyWith(
                                  color: Theme.of(context).colorScheme.primary,
                                  fontWeight: FontWeight.w700,
                                ),
                          ),
                          const SizedBox(height: 4),
                          Text(
                            c.subject,
                            style: Theme.of(context).textTheme.titleSmall
                                ?.copyWith(fontWeight: FontWeight.w600),
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                          ),
                          const Spacer(),
                          Text(
                            [c.person, c.room]
                                .whereType<String>()
                                .where((s) => s.isNotEmpty)
                                .join(' · '),
                            style: Theme.of(context).textTheme.bodySmall,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                          ),
                        ],
                      ),
                    ),
                  ),
                ),
              );
            },
          ),
        );
      },
    );
  }
}

/// Faculty dashboard shortcut tiles (shared [QuickActionsGrid]).
class _QuickActions extends StatelessWidget {
  const _QuickActions();

  static const _items = <(String, IconData, String)>[
    ('/faculty/attendance', Icons.fact_check_outlined, 'Attendance'),
    ('/faculty/attendance/daily', Icons.touch_app_outlined, 'My attendance'),
    (
      '/faculty/attendance/daily-summary',
      Icons.calendar_today_outlined,
      'Daily summary',
    ),
    ('/faculty/attendance/summary', Icons.query_stats, 'Attendance %'),
    (
      '/faculty/attendance/my-summary',
      Icons.event_available_outlined,
      'My summary',
    ),
    ('/faculty/assignments', Icons.assignment_outlined, 'Assignments'),
    ('/faculty/exams', Icons.quiz_outlined, 'Exams'),
    ('/faculty/exams/view-marks', Icons.visibility_outlined, 'View marks'),
    ('/faculty/my-subjects', Icons.menu_book_outlined, 'My subjects'),
    ('/faculty/materials', Icons.folder_shared_outlined, 'Materials'),
    ('/faculty/leaves', Icons.beach_access_outlined, 'My leaves'),
    ('/faculty/payslips', Icons.receipt_long_outlined, 'Payslips'),
    ('/faculty/approvals', Icons.approval_outlined, 'Approvals'),
    ('/faculty/timetable', Icons.calendar_month_outlined, 'Timetable'),
  ];

  @override
  Widget build(BuildContext context) {
    return QuickActionsGrid(
      actions: [
        for (final (route, icon, label) in _items)
          QuickAction(icon: icon, label: label, onTap: () => context.push(route)),
      ],
    );
  }
}
