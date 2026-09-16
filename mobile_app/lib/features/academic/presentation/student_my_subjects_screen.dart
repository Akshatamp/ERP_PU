import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_exception.dart';
import '../../../core/widgets/common.dart';
import '../../../theme/app_theme.dart';
import '../../auth/presentation/auth_controller.dart';
import '../data/academic_repository.dart';

/// Student "My subjects" — subjects from the section's published timetable,
/// plus the optional-language (elective) choice.
class StudentMySubjectsScreen extends ConsumerWidget {
  const StudentMySubjectsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final subjects = ref.watch(mySubjectsProvider);
    final courseYearId = ref
        .watch(authUserProvider)
        ?.studentProfile
        ?.currentYearId;

    return Scaffold(
      appBar: AppBar(title: const Text('My subjects')),
      body: RefreshIndicator(
        onRefresh: () async {
          ref.invalidate(mySubjectsProvider);
          ref.invalidate(electiveSelectionProvider);
          if (courseYearId != null) {
            ref.invalidate(electiveOptionsProvider(courseYearId));
          }
        },
        child: ListView(
          padding: const EdgeInsets.all(12),
          children: [
            SectionHeader(title: 'Subjects'),
            subjects.when(
              loading: () => const InlineSkeleton(height: 120),
              error: (e, _) => ErrorRetryView(
                message: 'Could not load your subjects.',
                onRetry: () => ref.invalidate(mySubjectsProvider),
              ),
              data: (rows) {
                if (rows.isEmpty) {
                  return const InlineEmpty(
                    icon: Icons.menu_book_outlined,
                    message:
                        'No subjects found for your account yet. This happens when your section\'s timetable is not published and no subjects are registered for you — please check with the office.',
                  );
                }
                return Card(
                  margin: EdgeInsets.zero,
                  child: Column(
                    children: [
                      for (final (i, r) in rows.indexed) ...[
                        if (i > 0) const Divider(height: 1),
                        ListTile(
                          leading: SizedBox(
                            width: 64,
                            child: Text(
                              r.code,
                              style: Theme.of(context).textTheme.labelMedium
                                  ?.copyWith(
                                    fontWeight: FontWeight.w700,
                                    color: Theme.of(
                                      context,
                                    ).colorScheme.primary,
                                  ),
                            ),
                          ),
                          title: Text(r.name),
                          trailing: StatusChip(status: r.status),
                        ),
                      ],
                    ],
                  ),
                );
              },
            ),
            SectionHeader(title: 'Optional language'),
            if (courseYearId == null)
              const InlineEmpty(
                icon: Icons.translate_outlined,
                message: 'Course year not assigned yet.',
              )
            else
              _ElectiveCard(courseYearId: courseYearId),
          ],
        ),
      ),
    );
  }
}

/// Elective status / picker card.
class _ElectiveCard extends ConsumerStatefulWidget {
  const _ElectiveCard({required this.courseYearId});

  final int courseYearId;

  @override
  ConsumerState<_ElectiveCard> createState() => _ElectiveCardState();
}

class _ElectiveCardState extends ConsumerState<_ElectiveCard> {
  int? _chosen;
  bool _busy = false;

  Future<void> _submit() async {
    final choice = _chosen;
    if (choice == null || _busy) return;
    setState(() => _busy = true);
    try {
      await ref
          .read(academicRepositoryProvider)
          .submitElectiveChoice(
            courseYearId: widget.courseYearId,
            subjectId: choice,
          );
      ref.invalidate(electiveSelectionProvider);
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
    final selection = ref.watch(electiveSelectionProvider);
    final options = ref.watch(electiveOptionsProvider(widget.courseYearId));

    return selection.when(
      loading: () => const InlineSkeleton(height: 72),
      error: (e, _) =>
          InlineError(message: 'Could not load your language choice.'),
      data: (sel) {
        final ac = context.appColors;
        if (sel != null) {
          return Card(
            margin: EdgeInsets.zero,
            child: ListTile(
              leading: Icon(
                sel.isApproved ? Icons.check_circle : Icons.hourglass_top,
                color: sel.isApproved ? ac.success : ac.warning,
              ),
              title: Text(
                sel.subjectName.isEmpty
                    ? 'Language choice submitted'
                    : sel.subjectName,
              ),
              subtitle: Text(
                sel.isApproved ? 'Approved' : 'Pending HOD approval',
              ),
              trailing: StatusChip(
                status: sel.isApproved ? 'approved' : 'pending',
              ),
            ),
          );
        }

        return options.when(
          loading: () => const InlineSkeleton(height: 72),
          error: (e, _) => const InlineError(
            message: 'Could not load optional language subjects.',
          ),
          data: (opts) {
            if (opts.isEmpty) {
              return const InlineEmpty(
                icon: Icons.translate_outlined,
                message:
                    'No optional language subjects are available for your course year yet.',
              );
            }
            return Card(
              margin: EdgeInsets.zero,
              child: Padding(
                padding: const EdgeInsets.all(14),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Choose your optional language',
                      style: Theme.of(context).textTheme.titleSmall,
                    ),
                    const SizedBox(height: 10),
                    DropdownButtonFormField<int>(
                      initialValue: _chosen,
                      isExpanded: true,
                      decoration: const InputDecoration(
                        border: OutlineInputBorder(),
                        labelText: 'Optional language',
                      ),
                      items: [
                        for (final o in opts)
                          DropdownMenuItem(
                            value: o.id,
                            child: Text(
                              o.code.isEmpty ? o.name : '${o.name} (${o.code})',
                              overflow: TextOverflow.ellipsis,
                            ),
                          ),
                      ],
                      onChanged: (v) => setState(() => _chosen = v),
                    ),
                    const SizedBox(height: 12),
                    Align(
                      alignment: Alignment.centerRight,
                      child: FilledButton(
                        onPressed: _chosen == null || _busy ? null : _submit,
                        child: Text(_busy ? 'Submitting…' : 'Submit choice'),
                      ),
                    ),
                  ],
                ),
              ),
            );
          },
        );
      },
    );
  }
}
