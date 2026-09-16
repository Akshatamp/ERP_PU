import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/network/api_exception.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/widgets/common.dart';
import '../../../theme/app_theme.dart';
import '../../academic/data/academic_repository.dart';
import '../../assignments/data/assignment_repository.dart';
import '../../attendance/data/attendance_repository.dart';
import '../../auth/presentation/auth_controller.dart';
import '../../timetable/data/timetable_repository.dart';
import '../data/dashboard_repository.dart';

/// Pending-assignment count for the student dashboard.
final pendingAssignmentsProvider = FutureProvider<int>((ref) async {
  ref.keepAlive();
  final items = await ref.watch(assignmentRepositoryProvider).myAssignments();
  return items.where((a) => a.submissionStatus == 'not_submitted').length;
});

/// Upcoming exams for the student dashboard (scheduled, dated today+).
final upcomingExamsProvider = FutureProvider<List<ExamScheduleItem>>((
  ref,
) async {
  ref.keepAlive();
  final all = await ref.watch(assignmentRepositoryProvider).examSchedules();
  final today = DateTime.now();
  final upcoming = all.where((e) {
    final d = Fmt.tryParse(e.date);
    return d != null &&
        !d.isBefore(DateTime(today.year, today.month, today.day));
  }).toList();
  upcoming.sort((a, b) {
    final da = Fmt.tryParse(a.date);
    final db = Fmt.tryParse(b.date);
    if (da == null && db == null) return 0;
    if (da == null) return 1;
    if (db == null) return -1;
    return da.compareTo(db);
  });
  return upcoming.take(5).toList();
});

/// Student home tab.
class StudentDashboard extends ConsumerWidget {
  const StudentDashboard({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final user = ref.watch(authUserProvider);
    final attendance = ref.watch(studentAttendanceSummaryProvider);
    final pending = ref.watch(pendingAssignmentsProvider);
    final dash = ref.watch(studentDashboardProvider);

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
      body: ref
          .watch(currentAcademicYearProvider)
          .when(
            skipLoadingOnReload: true,
            skipLoadingOnRefresh: true,
            loading: () => const Center(child: CircularProgressIndicator()),
            error: (e, _) => ErrorRetryView.fromException(
              ApiException.from(e),
              onRetry: () async => ref.invalidate(currentAcademicYearProvider),
            ),
            // `todayClassesProvider` chains through studentTimetable →
            // academic-year providers; starting it only once the year
            // data exists keeps that cascade out of the widget build
            // phase (riverpod schedules refreshes with setState on the
            // ProviderScope — a mid-build schedule crashes the frame).
            data: (_) {
              final today = ref.watch(todayClassesProvider);
              return RefreshIndicator(
                onRefresh: () async {
                  ref.invalidate(todayClassesProvider);
                  ref.invalidate(studentAttendanceSummaryProvider);
                  ref.invalidate(pendingAssignmentsProvider);
                  ref.invalidate(upcomingExamsProvider);
                  ref.invalidate(studentDashboardProvider);
                },
                child: ListView(
                  // Always scrollable so the page remains draggable (and
                  // pull-to-refresh works) even when the dashboard content
                  // fits the screen on a large device or sparse data.
                  physics: const AlwaysScrollableScrollPhysics(),
                  padding: const EdgeInsets.all(12),
                  children: [
                    _StatGrid(
                      attendance: attendance,
                      pending: pending,
                      dash: dash,
                      todayCount: today.value?.length,
                    ),
                    SectionHeader(title: "Today's classes"),
                    _TodayClasses(today: today),
                    _StudentInfoCard(dash: dash),
                    _SubjectAttendance(dash: dash),
                    SectionHeader(title: 'Upcoming exams'),
                    const _UpcomingExams(),
                    _Deadlines(dash: dash),
                    _RecentLeaves(dash: dash),
                    SectionHeader(title: 'Quick actions'),
                    _QuickActions(onTap: (route) => context.push(route)),
                  ],
                ),
              );
            },
          ),
    );
  }
}

/// 2×2 stat grid — each cell is an independent provider so a failed call
/// only degrades its own card.
class _StatGrid extends StatelessWidget {
  const _StatGrid({
    required this.attendance,
    required this.pending,
    required this.dash,
    this.todayCount,
  });

  final AsyncValue<StudentAttendanceSummary> attendance;
  final AsyncValue<int> pending;
  final AsyncValue<StudentDashboardData> dash;
  final int? todayCount;

  @override
  Widget build(BuildContext context) {
    final ac = context.appColors;
    final d = dash.value;
    return GridView(
      shrinkWrap: true,
      physics: const NeverScrollableScrollPhysics(),
      padding: EdgeInsets.zero,
      gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
        crossAxisCount: 2,
        mainAxisSpacing: 10,
        crossAxisSpacing: 10,
        // Tall enough for icon + value + label + sub at natural text sizes
        // so card content never overlaps (see StatCard).
        mainAxisExtent: 140,
      ),
      children: [
        StatCard(
          label: "Today's classes",
          icon: Icons.co_present_outlined,
          value: todayCount == null ? '…' : '$todayCount',
          onTap: () => context.push('/student/timetable'),
        ),
        attendance.when(
          data: (s) => StatCard(
            label: 'Attendance',
            icon: Icons.fact_check_outlined,
            value: Fmt.percent(s.overallPercentage),
            sub: '${s.subjects.length} subjects',
            color: ac.success,
            onTap: () => context.push('/student/attendance'),
          ),
          loading: () => const StatCard(
            label: 'Attendance',
            icon: Icons.fact_check_outlined,
            value: '…',
          ),
          error: (e, _) => StatCard(
            label: 'Attendance',
            icon: Icons.fact_check_outlined,
            value: '—',
            color: ac.warning,
            onTap: () => context.push('/student/attendance'),
          ),
        ),
        StatCard(
          label: 'Current year',
          icon: Icons.school_outlined,
          value: d == null || d.currentYear.isEmpty ? '…' : d.currentYear,
          onTap: () => context.push('/student/timetable'),
        ),
        pending.when(
          data: (n) => StatCard(
            label: 'Pending assignments',
            icon: Icons.pending_actions_outlined,
            value: '$n',
            sub: n == 0 ? 'All done!' : 'Due soon',
            color: n == 0 ? ac.success : ac.accentGradient[0],
            onTap: () => context.push('/student/assignments'),
          ),
          loading: () => const StatCard(
            label: 'Assignments',
            icon: Icons.pending_actions_outlined,
            value: '…',
          ),
          error: (e, _) => StatCard(
            label: 'Assignments',
            icon: Icons.pending_actions_outlined,
            value: '—',
            onTap: () => context.push('/student/assignments'),
          ),
        ),
        StatCard(
          label: 'Fee due',
          icon: Icons.payments_outlined,
          value: d == null ? '…' : Fmt.money(d.feeDue),
          color: d == null ? null : (d.feeDue == 0 ? ac.success : ac.danger),
          onTap: () => context.push('/student/fees'),
        ),
        StatCard(
          label: 'Pending leaves',
          icon: Icons.beach_access_outlined,
          value: d == null ? '…' : '${d.pendingLeaveCount}',
          color: d == null || d.pendingLeaveCount == 0
              ? ac.success
              : ac.warning,
          onTap: () => context.push('/student/leaves'),
        ),
      ],
    );
  }
}

/// Student identity card (name / ID / roll / program / year / section) —
/// mirrors the web dashboard "Student Information" list.
class _StudentInfoCard extends StatelessWidget {
  const _StudentInfoCard({required this.dash});

  final AsyncValue<StudentDashboardData> dash;

  @override
  Widget build(BuildContext context) {
    if (!dash.hasValue) return const SizedBox.shrink();
    final info = dash.requireValue.info;
    final rows = <(String, String)>[
      if (info.name.isNotEmpty) ('Name', info.name),
      if (info.studentId.isNotEmpty) ('Student ID', info.studentId),
      if (info.rollNumber?.isNotEmpty ?? false)
        ('Roll number', info.rollNumber!),
      if (info.program.isNotEmpty) ('Program', info.program),
      if (info.year.isNotEmpty) ('Year', info.year),
      if (info.section?.isNotEmpty ?? false) ('Section', info.section!),
    ];
    if (rows.isEmpty) return const SizedBox.shrink();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const SectionHeader(title: 'Student info'),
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

/// Subject-wise attendance bars (web dashboard chart).
class _SubjectAttendance extends StatelessWidget {
  const _SubjectAttendance({required this.dash});

  final AsyncValue<StudentDashboardData> dash;

  @override
  Widget build(BuildContext context) {
    final subjects =
        dash.value?.subjects ?? const <DashboardSubjectAttendance>[];
    if (subjects.isEmpty) return const SizedBox.shrink();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const SectionHeader(title: 'Subject-wise attendance'),
        Card(
          margin: EdgeInsets.zero,
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: Column(
              children: [
                for (final sub in subjects.take(6))
                  AttendanceBar(
                    label: sub.subjectCode.isEmpty
                        ? sub.subjectName
                        : '${sub.subjectCode} · ${sub.subjectName}',
                    present: sub.present,
                    total: sub.totalClasses,
                    subtitle: sub.percentage == null
                        ? null
                        : Fmt.percent(sub.percentage),
                  ),
              ],
            ),
          ),
        ),
      ],
    );
  }
}

/// Upcoming assignment deadlines (web dashboard list).
class _Deadlines extends StatelessWidget {
  const _Deadlines({required this.dash});

  final AsyncValue<StudentDashboardData> dash;

  @override
  Widget build(BuildContext context) {
    final items =
        dash.value?.deadlines ?? const <DashboardAssignmentDeadline>[];
    if (items.isEmpty) return const SizedBox.shrink();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const SectionHeader(title: 'Assignment deadlines'),
        for (final a in items.take(5))
          Card(
            margin: const EdgeInsets.only(bottom: 8),
            child: ListTile(
              dense: true,
              leading: const Icon(Icons.assignment_outlined),
              title: Text(
                a.title,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
              ),
              subtitle: Text(
                [
                  if (a.subjectName.isNotEmpty) a.subjectName,
                  if (a.dueDate != null && a.dueDate!.isNotEmpty)
                    'Due ${Fmt.date(a.dueDate)}',
                ].join(' · '),
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
              ),
              trailing: a.status.isEmpty ? null : StatusChip(status: a.status),
              onTap: () => context.push('/student/assignments'),
            ),
          ),
      ],
    );
  }
}

/// Recent leave applications (web dashboard list).
class _RecentLeaves extends StatelessWidget {
  const _RecentLeaves({required this.dash});

  final AsyncValue<StudentDashboardData> dash;

  @override
  Widget build(BuildContext context) {
    final items = dash.value?.recentLeaves ?? const <DashboardRecentLeave>[];
    if (items.isEmpty) return const SizedBox.shrink();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const SectionHeader(title: 'Recent leaves'),
        for (final l in items.take(5))
          Card(
            margin: const EdgeInsets.only(bottom: 8),
            child: ListTile(
              dense: true,
              leading: const Icon(Icons.beach_access_outlined),
              title: Text(
                l.leaveType,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
              ),
              subtitle: Text(
                [
                  if (l.fromDate != null && l.fromDate!.isNotEmpty)
                    Fmt.date(l.fromDate),
                  if (l.toDate != null && l.toDate!.isNotEmpty)
                    'to ${Fmt.date(l.toDate)}',
                  if (l.totalDays > 0)
                    '${l.totalDays.round()} '
                        'day${l.totalDays.round() == 1 ? '' : 's'}',
                ].join(' · '),
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
              ),
              trailing: l.status.isEmpty ? null : StatusChip(status: l.status),
              onTap: () => context.push('/student/leaves'),
            ),
          ),
      ],
    );
  }
}

/// Today's period cards (horizontal scroll).
class _TodayClasses extends StatelessWidget {
  const _TodayClasses({required this.today});

  final AsyncValue<List<TimetableCell>> today;

  @override
  Widget build(BuildContext context) {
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
                          style: Theme.of(
                            context,
                          ).textTheme.bodySmall?.copyWith(
                            color: Theme.of(
                              context,
                            ).colorScheme.onSurfaceVariant,
                          ),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                        ),
                      ],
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

/// Upcoming exams (compact rows).
class _UpcomingExams extends ConsumerWidget {
  const _UpcomingExams();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final exams = ref.watch(upcomingExamsProvider);
    return exams.when(
      loading: () => const InlineSkeleton(height: 64),
      error: (e, _) => const InlineError(message: 'Could not load exams.'),
      data: (list) {
        if (list.isEmpty) {
          return const InlineEmpty(
            icon: Icons.event_busy_outlined,
            message: 'No upcoming exams scheduled.',
          );
        }
        return Column(
          children: [
            for (final exam in list)
              Card(
                margin: const EdgeInsets.only(bottom: 8),
                child: ListTile(
                  dense: true,
                  leading: const Icon(Icons.quiz_outlined),
                  title: Text(
                    '${exam.subjectName} · ${exam.examTypeName}',
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                  ),
                  subtitle: Text(
                    '${Fmt.date(exam.date)} · ${Fmt.time(exam.start)}'
                    '${exam.room == null || exam.room!.isEmpty ? '' : ' · ${exam.room}'}',
                  ),
                ),
              ),
          ],
        );
      },
    );
  }
}

/// Dashboard shortcut tiles (shared [QuickActionsGrid]).
class _QuickActions extends StatelessWidget {
  const _QuickActions({required this.onTap});

  final void Function(String route) onTap;

  static const _items = <(String, IconData, String)>[
    ('/student/attendance', Icons.fact_check_outlined, 'Attendance'),
    ('/student/assignments', Icons.assignment_outlined, 'Assignments'),
    ('/student/exams', Icons.quiz_outlined, 'Exams'),
    ('/student/results', Icons.emoji_events_outlined, 'Results'),
    ('/student/my-subjects', Icons.menu_book_outlined, 'My subjects'),
    ('/student/materials', Icons.folder_shared_outlined, 'Materials'),
    ('/student/documents', Icons.description_outlined, 'Documents'),
    ('/student/fees', Icons.payments_outlined, 'Fees'),
    ('/student/leaves', Icons.beach_access_outlined, 'Leaves'),
  ];

  @override
  Widget build(BuildContext context) {
    return QuickActionsGrid(
      actions: [
        for (final (route, icon, label) in _items)
          QuickAction(icon: icon, label: label, onTap: () => onTap(route)),
      ],
    );
  }
}
