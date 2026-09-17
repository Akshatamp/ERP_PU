import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_exception.dart';
import '../../../core/widgets/common.dart';
import '../data/academic_repository.dart';

/// Faculty "My subjects" — the subjects allocated to the caller
/// (`/academic/faculty-subject-allocations/`), mirroring the web's
/// `/faculty-allocations/` page seen by a faculty login.
class FacultyMySubjectsScreen extends ConsumerWidget {
  const FacultyMySubjectsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final allocations = ref.watch(myAllocationsProvider);
    return Scaffold(
      appBar: AppBar(title: const Text('My subjects')),
      body: allocations.when(
        skipLoadingOnReload: true,
        skipLoadingOnRefresh: true,
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (e, _) => ListView(
          children: [
            const SizedBox(height: 80),
            ErrorRetryView.fromException(
              ApiException.from(e),
              onRetry: () async => ref.invalidate(myAllocationsProvider),
            ),
          ],
        ),
        data: (list) {
          if (list.isEmpty) {
            return const EmptyView(
              icon: Icons.menu_book_outlined,
              message:
                  'No subjects allocated to you yet — they appear here once '
                  'the admin assigns your subjects.',
            );
          }
          return RefreshIndicator(
            onRefresh: () async => ref.invalidate(myAllocationsProvider),
            child: ListView.separated(
              padding: const EdgeInsets.all(12),
              itemCount: list.length,
              separatorBuilder: (_, _) => const SizedBox(height: 8),
              itemBuilder: (context, i) {
                final a = list[i];
                return Card(
                  margin: EdgeInsets.zero,
                  child: ListTile(
                    leading: CircleAvatar(
                      backgroundColor: Theme.of(
                        context,
                      ).colorScheme.primaryContainer,
                      child: Text(
                        a.subjectCode.isEmpty ? 'S' : a.subjectCode[0],
                        style: TextStyle(
                          color: Theme.of(context).colorScheme.primary,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                    ),
                    title: Text(
                      a.subjectName.isEmpty ? a.subjectCode : a.subjectName,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                    ),
                    subtitle: Text(
                      [
                        if (a.subjectCode.isNotEmpty) a.subjectCode,
                        if (a.sectionName.isNotEmpty) a.sectionName,
                      ].join(' · '),
                    ),
                    trailing: a.isElective
                        ? const StatusChip(status: 'elective')
                        : null,
                  ),
                );
              },
            ),
          );
        },
      ),
    );
  }
}