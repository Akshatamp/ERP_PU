import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_exception.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/widgets/common.dart';
import '../data/hr_repository.dart';
import '../../dashboard/presentation/faculty_dashboard.dart';

/// Faculty HR self-service: leave balances, my leaves, apply.
class FacultyLeavesScreen extends ConsumerWidget {
  const FacultyLeavesScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final balance = ref.watch(leaveBalanceProvider);
    return Scaffold(
      appBar: AppBar(title: const Text('My leaves')),
      body: RefreshIndicator(
        onRefresh: () async {
          ref.invalidate(leaveBalanceProvider);
          ref.invalidate(myLeavesProvider);
        },
        child: ListView(
          padding: const EdgeInsets.all(12),
          children: [
            SectionHeader(title: 'Leave balance'),
            balance.when(
              loading: () => const InlineSkeleton(height: 64),
              error: (e, _) => InlineError(
                message: e is ApiException
                    ? e.message
                    : 'Could not load leave balance.',
              ),
              data: (rows) {
                if (rows.isEmpty) {
                  return const InlineEmpty(
                    icon: Icons.beach_access_outlined,
                    message: 'No leave balance assigned yet.',
                  );
                }
                return Column(
                  children: [
                    for (final r in rows)
                      Card(
                        margin: const EdgeInsets.only(bottom: 8),
                        child: ListTile(
                          title: Text(r.leaveType),
                          subtitle: Text(
                            'Used ${Fmt.marks(r.used)} of ${Fmt.marks(r.total)}',
                          ),
                          trailing: Text(
                            Fmt.marks(r.remaining),
                            style: Theme.of(context).textTheme.titleMedium
                                ?.copyWith(
                                  fontWeight: FontWeight.w700,
                                  color: r.remaining > 2
                                      ? Theme.of(context).colorScheme.primary
                                      : Theme.of(context).colorScheme.error,
                                ),
                          ),
                        ),
                      ),
                  ],
                );
              },
            ),
            SectionHeader(title: 'My applications'),
            const _MyLeaves(),
            const SizedBox(height: 24),
            FilledButton.tonalIcon(
              onPressed: () => _openApplySheet(context),
              icon: const Icon(Icons.add),
              label: const Text('Apply for leave'),
            ),
          ],
        ),
      ),
    );
  }

  void _openApplySheet(BuildContext context) {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (_) => const _HrApplySheet(),
    );
  }
}

class _MyLeaves extends ConsumerWidget {
  const _MyLeaves();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final leaves = ref.watch(myLeavesProvider);
    return leaves.when(
      loading: () => const InlineSkeleton(height: 64),
      error: (e, _) =>
          const InlineError(message: 'Could not load your applications.'),
      data: (list) {
        if (list.isEmpty) {
          return const InlineEmpty(
            icon: Icons.inbox_outlined,
            message: 'No leave applications yet.',
          );
        }
        return Column(
          children: [
            for (final l in list)
              Card(
                margin: const EdgeInsets.only(bottom: 8),
                child: ListTile(
                  dense: true,
                  title: Text(
                    '${l.leaveTypeName} · ${Fmt.date(l.fromDate)} – ${Fmt.date(l.toDate)}',
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                  ),
                  subtitle: Text(
                    l.rejectionReason.isEmpty
                        ? l.reason
                        : '${l.reason} — ${l.rejectionReason}',
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                  ),
                  trailing: StatusChip(status: l.status),
                ),
              ),
          ],
        );
      },
    );
  }
}

/// HR leave apply sheet (types loaded from `/hr/leave-types/`).
class _HrApplySheet extends ConsumerStatefulWidget {
  const _HrApplySheet();

  @override
  ConsumerState<_HrApplySheet> createState() => _HrApplySheetState();
}

class _HrApplySheetState extends ConsumerState<_HrApplySheet> {
  final _reason = TextEditingController();
  final _contact = TextEditingController();
  LeaveTypeRec? _type;
  DateTime? _from;
  DateTime? _to;
  bool _saving = false;
  String? _error;

  @override
  void dispose() {
    _reason.dispose();
    _contact.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    final type = _type;
    final from = _from;
    final to = _to;
    if (type == null) {
      setState(() => _error = 'Pick a leave type.');
      return;
    }
    if (from == null || to == null) {
      setState(() => _error = 'Pick the from and to dates.');
      return;
    }
    if (to.isBefore(from)) {
      setState(() => _error = 'The end date cannot be before the start date.');
      return;
    }
    if (_reason.text.trim().isEmpty) {
      setState(() => _error = 'Give a reason for the leave.');
      return;
    }
    final days = to.difference(from).inDays + 1;
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      await ref
          .read(hrRepositoryProvider)
          .applyLeave(
            leaveTypeId: '${type.id}',
            fromDateIso: Fmt.isoDate(from),
            toDateIso: Fmt.isoDate(to),
            totalDays: '$days',
            reason: _reason.text.trim(),
            contact: _contact.text.trim(),
          );
      ref.invalidate(myLeavesProvider);
      ref.invalidate(leaveBalanceProvider);
      ref.invalidate(pendingHrApprovalsProvider);
      if (!mounted) return;
      Navigator.of(context).pop();
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(const SnackBar(content: Text('Leave applied.')));
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _error = e.message;
        _saving = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final typesAsync = ref.watch(hrLeaveTypesProvider);
    return Padding(
      padding: EdgeInsets.only(
        left: 20,
        right: 20,
        bottom: MediaQuery.of(context).viewInsets.bottom + 24,
      ),
      child: ListView(
        shrinkWrap: true,
        children: [
          Text(
            'Apply for leave',
            style: Theme.of(
              context,
            ).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 14),
          typesAsync.when(
            loading: () => const InlineSkeleton(height: 56),
            error: (e, _) =>
                const InlineError(message: 'Could not load leave types.'),
            data: (types) => DropdownButtonFormField<LeaveTypeRec>(
              initialValue: _type,
              isExpanded: true,
              items: [
                for (final t in types)
                  DropdownMenuItem(
                    value: t,
                    child: Text(t.name, overflow: TextOverflow.ellipsis),
                  ),
              ],
              onChanged: (t) => _type = t,
              decoration: const InputDecoration(labelText: 'Leave type'),
            ),
          ),
          const SizedBox(height: 10),
          Row(
            children: [
              Expanded(
                child: ListTile(
                  contentPadding: EdgeInsets.zero,
                  leading: const Icon(Icons.event_outlined),
                  title: Text(_from == null ? 'From date' : Fmt.date(_from)),
                  onTap: () async {
                    final d = await _pickDate(context, _from);
                    if (d != null) setState(() => _from = d);
                  },
                ),
              ),
              Expanded(
                child: ListTile(
                  contentPadding: EdgeInsets.zero,
                  leading: const Icon(Icons.event_outlined),
                  title: Text(_to == null ? 'To date' : Fmt.date(_to)),
                  onTap: () async {
                    final d = await _pickDate(context, _to ?? _from);
                    if (d != null) setState(() => _to = d);
                  },
                ),
              ),
            ],
          ),
          TextField(
            controller: _reason,
            maxLines: 3,
            decoration: const InputDecoration(
              labelText: 'Reason',
              alignLabelWithHint: true,
            ),
          ),
          const SizedBox(height: 10),
          TextField(
            controller: _contact,
            keyboardType: TextInputType.phone,
            decoration: const InputDecoration(
              labelText: 'Contact during leave (optional)',
            ),
          ),
          if (_error != null) ...[
            const SizedBox(height: 8),
            InlineError(message: _error!),
          ],
          const SizedBox(height: 16),
          SizedBox(
            width: double.infinity,
            child: FilledButton(
              onPressed: _saving ? null : _submit,
              child: _saving
                  ? const SizedBox(
                      width: 18,
                      height: 18,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Text('Apply'),
            ),
          ),
        ],
      ),
    );
  }

  Future<DateTime?> _pickDate(BuildContext context, DateTime? initial) {
    return showDatePicker(
      context: context,
      initialDate: initial ?? DateTime.now(),
      firstDate: DateTime.now().subtract(const Duration(days: 30)),
      lastDate: DateTime.now().add(const Duration(days: 365)),
    );
  }
}
