import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/widgets/common.dart';
import '../../academic/data/academic_repository.dart';
import '../../timetable/data/timetable_repository.dart';

/// Faculty "Classes" tab: today's schedule + allocated sections + a
/// launch point for attendance marking.
class FacultyClassesScreen extends ConsumerWidget {
  const FacultyClassesScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final today = ref.watch(todayClassesProvider);
    final sections = ref.watch(allocatedSectionsProvider);

    return Scaffold(
      appBar: AppBar(title: const Text('My classes')),
      body: RefreshIndicator(
        onRefresh: () async {
          ref.invalidate(todayClassesProvider);
          ref.invalidate(allocatedSectionsProvider);
        },
        child: ListView(
          padding: const EdgeInsets.all(12),
          children: [
            SectionHeader(title: "Today's schedule"),
            today.when(
              loading: () => const InlineSkeleton(height: 96),
              error: (e, _) => const InlineError(),
              data: (cells) {
                if (cells.isEmpty) {
                  return const InlineEmpty(
                    icon: Icons.weekend_outlined,
                    message: 'No classes today.',
                  );
                }
                return Column(
                  children: [
                    for (final c in cells)
                      Card(
                        margin: const EdgeInsets.only(bottom: 8),
                        child: ListTile(
                          leading: SizedBox(
                            // Wide enough for `09:00-10:00` on one line.
                            width: 78,
                            child: Text(
                              c.slot,
                              style: Theme.of(context).textTheme.labelMedium
                                  ?.copyWith(
                                    fontWeight: FontWeight.w700,
                                    color: Theme.of(
                                      context,
                                    ).colorScheme.primary,
                                  ),
                            ),
                          ),
                          title: Text(c.subject),
                          subtitle: Text(
                            [c.person, c.room]
                                .whereType<String>()
                                .where((s) => s.isNotEmpty)
                                .join(' · '),
                          ),
                          trailing: FilledButton.tonal(
                            onPressed: () =>
                                context.push('/faculty/attendance'),
                            child: const Text('Mark'),
                          ),
                        ),
                      ),
                  ],
                );
              },
            ),
            SectionHeader(title: 'Allocated sections'),
            sections.when(
              loading: () => const InlineSkeleton(height: 64),
              error: (e, _) => const InlineError(),
              data: (list) {
                if (list.isEmpty) {
                  return const InlineEmpty(
                    icon: Icons.account_tree_outlined,
                    message: 'No sections allocated yet.',
                  );
                }
                return Card(
                  margin: EdgeInsets.zero,
                  child: Column(
                    children: [
                      for (final s in list)
                        ListTile(
                          leading: const Icon(Icons.account_tree_outlined),
                          title: Text(s.fullName),
                          subtitle: Text('${s.studentCount} students'),
                          trailing: const Icon(Icons.chevron_right),
                          onTap: () => context.push('/faculty/attendance'),
                        ),
                    ],
                  ),
                );
              },
            ),
          ],
        ),
      ),
    );
  }
}
