import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_exception.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/widgets/common.dart';
import '../data/exam_repository.dart';

/// Student results: approved marks grouped by exam type + grade card.
class StudentResultsScreen extends ConsumerWidget {
  const StudentResultsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final marks = ref.watch(myMarksProvider);
    return DefaultTabController(
      length: 2,
      child: Scaffold(
        appBar: AppBar(
          title: const Text('Results'),
          bottom: const TabBar(
            tabs: [
              Tab(text: 'Marks'),
              Tab(text: 'Grade card'),
            ],
          ),
        ),
        body: TabBarView(
          children: [
            marks.when(
              skipLoadingOnReload: true,
              skipLoadingOnRefresh: true,
              loading: () => const Center(child: CircularProgressIndicator()),
              error: (e, _) => ListView(
                children: [
                  const SizedBox(height: 80),
                  ErrorRetryView.fromException(
                    ApiException.from(e),
                    onRetry: () async => ref.invalidate(myMarksProvider),
                  ),
                ],
              ),
              data: (entries) {
                if (entries.isEmpty) {
                  return ListView(
                    children: [
                      const SizedBox(height: 120),
                      EmptyView(
                        icon: Icons.emoji_events_outlined,
                        message:
                            'No published marks yet — results appear '
                            'here once faculty entries are approved.',
                      ),
                    ],
                  );
                }
                final groups = <String, List<MarksEntryItem>>{};
                for (final m in entries) {
                  groups.putIfAbsent(m.examTypeLabel, () => []).add(m);
                }
                return RefreshIndicator(
                  onRefresh: () async => ref.invalidate(myMarksProvider),
                  child: ListView(
                    padding: const EdgeInsets.all(12),
                    children: [
                      for (final entry in groups.entries) ...[
                        SectionHeader(title: entry.key),
                        Card(
                          margin: EdgeInsets.zero,
                          clipBehavior: Clip.antiAlias,
                          child: Column(
                            children: [
                              for (final m in entry.value)
                                ListTile(
                                  dense: true,
                                  title: Text(
                                    '${m.subjectName} (${m.subjectCode})',
                                    maxLines: 1,
                                    overflow: TextOverflow.ellipsis,
                                  ),
                                  subtitle: m.remarks.isEmpty
                                      ? null
                                      : Text(
                                          m.remarks,
                                          maxLines: 1,
                                          overflow: TextOverflow.ellipsis,
                                        ),
                                  trailing: m.isAbsent
                                      ? const StatusChip(status: 'absent')
                                      : Text(
                                          '${Fmt.marks(m.marks ?? 0)} / ${Fmt.marks(m.maxMarks)}',
                                          style: Theme.of(context)
                                              .textTheme
                                              .titleSmall
                                              ?.copyWith(
                                                fontWeight: FontWeight.w700,
                                                color:
                                                    (m.maxMarks > 0 &&
                                                        m.marks != null &&
                                                        m.marks! >= m.passMarks)
                                                    ? Theme.of(
                                                        context,
                                                      ).colorScheme.primary
                                                    : Theme.of(
                                                        context,
                                                      ).colorScheme.error,
                                              ),
                                        ),
                                ),
                            ],
                          ),
                        ),
                      ],
                    ],
                  ),
                );
              },
            ),
            const _GradeCardTab(),
          ],
        ),
      ),
    );
  }
}

/// Published grade card (server-rendered data, native card).
class _GradeCardTab extends ConsumerWidget {
  const _GradeCardTab();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final card = ref.watch(gradeCardProvider);
    return card.when(
      skipLoadingOnReload: true,
      skipLoadingOnRefresh: true,
      loading: () => const Center(child: CircularProgressIndicator()),
      error: (e, _) => ListView(
        children: [
          const SizedBox(height: 80),
          ErrorRetryView.fromException(
            ApiException.from(e),
            onRetry: () async => ref.invalidate(gradeCardProvider),
          ),
        ],
      ),
      data: (g) {
        if (g == null) {
          return ListView(
            children: const [
              SizedBox(height: 120),
              EmptyView(
                icon: Icons.workspace_premium_outlined,
                message: 'No grade card published yet.',
              ),
            ],
          );
        }
        final theme = Theme.of(context);
        final cs = theme.colorScheme;
        return ListView(
          padding: const EdgeInsets.all(12),
          children: [
            Card(
              margin: EdgeInsets.zero,
              clipBehavior: Clip.antiAlias,
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Expanded(
                          child: Text(
                            g.studentName,
                            style: theme.textTheme.titleMedium?.copyWith(
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                        ),
                        StatusChip(
                          status: g.result.isEmpty ? 'pass' : g.result,
                        ),
                      ],
                    ),
                    Text(
                      '${g.classTitle}${g.rollNumber.isEmpty ? '' : ' · Roll ${g.rollNumber}'}',
                      style: theme.textTheme.bodySmall?.copyWith(
                        color: cs.onSurfaceVariant,
                      ),
                    ),
                    const Divider(height: 24),
                    for (final s in g.subjects)
                      Padding(
                        padding: const EdgeInsets.only(bottom: 8),
                        child: Row(
                          children: [
                            Expanded(
                              child: Text(
                                s.subjectName.isEmpty
                                    ? s.subjectCode
                                    : s.subjectName,
                                overflow: TextOverflow.ellipsis,
                              ),
                            ),
                            Text(
                              '${Fmt.marks(s.marksObtained)} / ${Fmt.marks(s.maxMarks)}'
                              '${s.grade.isEmpty ? '' : '  ·  ${s.grade}'}',
                              style: theme.textTheme.bodyMedium?.copyWith(
                                fontWeight: FontWeight.w600,
                                color: s.isPass ? cs.primary : cs.error,
                              ),
                            ),
                          ],
                        ),
                      ),
                    if (g.subjects.isEmpty)
                      Text(
                        'Subject marks will appear here once published.',
                        style: theme.textTheme.bodySmall?.copyWith(
                          color: cs.onSurfaceVariant,
                        ),
                      ),
                    const Divider(height: 24),
                    Row(
                      children: [
                        if (g.percentage != null) ...[
                          Text(
                            'Percentage: ${Fmt.percent(g.percentage)}',
                            style: theme.textTheme.titleSmall?.copyWith(
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                          const Spacer(),
                        ],
                        if (g.grade.isNotEmpty)
                          Text(
                            'Grade: ${g.grade}',
                            style: theme.textTheme.titleSmall?.copyWith(
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                      ],
                    ),
                    if (g.rank.isNotEmpty)
                      Padding(
                        padding: const EdgeInsets.only(top: 4),
                        child: Text('Rank: ${g.rank}'),
                      ),
                  ],
                ),
              ),
            ),
          ],
        );
      },
    );
  }
}
