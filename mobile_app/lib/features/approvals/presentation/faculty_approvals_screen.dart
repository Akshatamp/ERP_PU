import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_exception.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/widgets/common.dart';
import '../../hr/data/hr_repository.dart';
import '../../dashboard/presentation/faculty_dashboard.dart';

/// Faculty approvals: student leave requests + HR leave applications.
class FacultyApprovalsScreen extends ConsumerWidget {
  const FacultyApprovalsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final studentLeaves = ref.watch(pendingStudentLeavesProvider);
    final hrLeaves = ref.watch(pendingHrApprovalsProvider);
    return Scaffold(
      appBar: AppBar(title: const Text('Approvals')),
      body: RefreshIndicator(
        onRefresh: () async {
          ref.invalidate(pendingStudentLeavesProvider);
          ref.invalidate(pendingHrApprovalsProvider);
        },
        child: ListView(
          padding: const EdgeInsets.all(12),
          children: [
            SectionHeader(title: 'Student leave requests'),
            studentLeaves.when(
              loading: () => const InlineSkeleton(height: 64),
              error: (e, _) => const InlineError(
                message: 'Could not load student leave requests.',
              ),
              data: (list) {
                if (list.isEmpty) {
                  return const InlineEmpty(
                    icon: Icons.check_circle_outline,
                    message: 'No student leaves awaiting you.',
                  );
                }
                return Column(
                  children: [
                    for (final l in list)
                      _LeaveCard(
                        title: l.employeeName.isEmpty
                            ? 'Student leave'
                            : l.employeeName,
                        subtitle:
                            '${l.leaveTypeName} · ${Fmt.date(l.fromDate)} – ${Fmt.date(l.toDate)}'
                            '${l.reason.isEmpty ? '' : ' · ${l.reason}'}',
                        onApprove: () => _decideStudent(context, ref, l, true),
                        onReject: () => _decideStudent(context, ref, l, false),
                      ),
                  ],
                );
              },
            ),
            SectionHeader(title: 'Staff leave approvals'),
            hrLeaves.when(
              loading: () => const InlineSkeleton(height: 64),
              error: (e, _) => const InlineError(
                message: 'Could not load staff leave applications.',
              ),
              data: (list) {
                if (list.isEmpty) {
                  return const InlineEmpty(
                    icon: Icons.check_circle_outline,
                    message: 'None awaiting your approval.',
                  );
                }
                return Column(
                  children: [
                    for (final l in list)
                      _LeaveCard(
                        title: l.employeeName.isEmpty
                            ? 'Staff leave'
                            : l.employeeName,
                        subtitle:
                            '${l.leaveTypeName} · ${Fmt.date(l.fromDate)} – ${Fmt.date(l.toDate)}',
                        onApprove: () => _decideHr(context, ref, l, true),
                        onReject: () => _decideHr(context, ref, l, false),
                      ),
                  ],
                );
              },
            ),
          ],
        ),
      ),
    );
  }

  Future<void> _decideStudent(
    BuildContext context,
    WidgetRef ref,
    LeaveApplication l,
    bool approve,
  ) async {
    final reason = await _rejectionReason(context, approve);
    if (reason == null && !approve) return;
    try {
      await ref
          .read(hrRepositoryProvider)
          .decideStudentLeave(
            id: l.id,
            approve: approve,
            rejectionReason: reason ?? '',
          );
      ref.invalidate(pendingStudentLeavesProvider);
    } on ApiException catch (e) {
      if (!context.mounted) return;
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(SnackBar(content: Text(e.message)));
    }
  }

  Future<void> _decideHr(
    BuildContext context,
    WidgetRef ref,
    LeaveApplication l,
    bool approve,
  ) async {
    final reason = await _rejectionReason(context, approve);
    if (reason == null && !approve) return;
    try {
      await ref
          .read(hrRepositoryProvider)
          .decideLeave(
            id: l.id,
            approve: approve,
            rejectionReason: reason ?? '',
          );
      ref.invalidate(pendingHrApprovalsProvider);
    } on ApiException catch (e) {
      if (!context.mounted) return;
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(SnackBar(content: Text(e.message)));
    }
  }

  /// Returns the typed reason (null when cancelled). Approves skip the
  /// dialog and return `''`.
  Future<String?> _rejectionReason(BuildContext context, bool approve) async {
    if (approve) return '';
    final controller = TextEditingController();
    final reason = await showDialog<String>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Rejection reason'),
        content: TextField(
          controller: controller,
          autofocus: true,
          maxLines: 3,
          decoration: const InputDecoration(
            hintText: 'Why is this leave rejected?',
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(context).pop(),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () => Navigator.of(context).pop(controller.text.trim()),
            child: const Text('Reject'),
          ),
        ],
      ),
    );
    controller.dispose();
    return reason;
  }
}

class _LeaveCard extends StatelessWidget {
  const _LeaveCard({
    required this.title,
    required this.subtitle,
    required this.onApprove,
    required this.onReject,
  });

  final String title;
  final String subtitle;
  final VoidCallback? onApprove;
  final VoidCallback? onReject;

  @override
  Widget build(BuildContext context) {
    return Card(
      margin: const EdgeInsets.only(bottom: 8),
      child: Padding(
        padding: const EdgeInsets.fromLTRB(16, 8, 16, 8),
        child: Column(
          children: [
            ListTile(
              contentPadding: EdgeInsets.zero,
              title: Text(
                title,
                style: const TextStyle(fontWeight: FontWeight.w600),
              ),
              subtitle: Text(subtitle),
            ),
            Row(
              mainAxisAlignment: MainAxisAlignment.end,
              children: [
                TextButton(onPressed: onReject, child: const Text('Reject')),
                const SizedBox(width: 8),
                FilledButton.tonal(
                  onPressed: onApprove,
                  child: const Text('Approve'),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}
