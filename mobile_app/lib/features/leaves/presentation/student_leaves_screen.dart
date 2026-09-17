import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_exception.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/widgets/common.dart';
import '../../../theme/app_theme.dart';
import '../../hr/data/hr_repository.dart';

/// Student leaves: stat cards (total / approved / pending / balance),
/// status tabs, request list with cancel, and the apply sheet.
class StudentLeavesScreen extends ConsumerStatefulWidget {
  const StudentLeavesScreen({super.key});

  @override
  ConsumerState<StudentLeavesScreen> createState() => _StudentLeavesScreenState();
}

class _StudentLeavesScreenState extends ConsumerState<StudentLeavesScreen> {
  static const _tabs = <String, String>{
    'all': 'All',
    'pending': 'Pending',
    'approved': 'Approved',
    'rejected': 'Rejected',
    'cancelled': 'Cancelled',
  };
  String _tab = 'all';

  @override
  Widget build(BuildContext context) {
    final leaves = ref.watch(myStudentLeavesProvider);
    return Scaffold(
      appBar: AppBar(
        title: const Text('My leaves'),
        actions: [
          IconButton(
            icon: const Icon(Icons.add),
            tooltip: 'Apply for leave',
            onPressed: () => _openApplySheet(context, ref),
          ),
        ],
      ),
      body: leaves.when(
        skipLoadingOnReload: true,
        skipLoadingOnRefresh: true,
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (e, _) => ListView(
          children: [
            const SizedBox(height: 80),
            ErrorRetryView.fromException(
              ApiException.from(e),
              onRetry: () async => ref.invalidate(myStudentLeavesProvider),
            ),
          ],
        ),
        data: (list) {
          final left = _compute(list);
          final visible = _tab == 'all'
              ? list
              : list.where((l) => l.status == _tab).toList();
          return RefreshIndicator(
            onRefresh: () async => ref.invalidate(myStudentLeavesProvider),
            child: ListView(
              padding: const EdgeInsets.all(12),
              children: [
                Row(
                  children: [
                    _Stat(
                      label: 'Total',
                      value: '${left['total']}',
                      icon: Icons.event_available_outlined,
                      color: Theme.of(context).colorScheme.primary,
                    ),
                    const SizedBox(width: 8),
                    _Stat(
                      label: 'Approved',
                      value: '${left['approved']}',
                      icon: Icons.check_circle_outline,
                      color: Theme.of(context).extension<AppThemeColors>()!.success,
                    ),
                    const SizedBox(width: 8),
                    _Stat(
                      label: 'Pending',
                      value: '${left['pending']}',
                      icon: Icons.hourglass_top,
                      color: Theme.of(context).extension<AppThemeColors>()!.warning,
                    ),
                    const SizedBox(width: 8),
                    _Stat(
                      label: 'Balance',
                      value: '${left['balance']}',
                      icon: Icons.beach_access_outlined,
                      color: Theme.of(context).extension<AppThemeColors>()!.info,
                    ),
                  ],
                ),
                const SizedBox(height: 12),
                FilterChips<String>(
                  choices: _tabs,
                  selected: _tab,
                  onSelected: (t) => setState(() => _tab = t),
                ),
                const SizedBox(height: 4),
                if (visible.isEmpty)
                  const Padding(
                    padding: EdgeInsets.only(top: 40),
                    child: EmptyView(
                      icon: Icons.beach_access_outlined,
                      message: 'No leaves here yet — tap + to apply.',
                    ),
                  )
                else
                  ...visible.map(
                    (l) => _LeaveCard(
                      l: l,
                      onCancel: () => _cancel(context, l),
                    ),
                  ),
              ],
            ),
          );
        },
      ),
    );
  }

  /// Mirrors `student_leaves.js` — a 20-day annual allowance drives the
  /// balance card (clamped at zero).
  static Map<String, int> _compute(List<StudentLeaveItem> list) {
    var total = 0;
    var approved = 0;
    var pending = 0;
    for (final l in list) {
      total += l.totalDays.round();
      if (l.status == 'approved') approved += l.totalDays.round();
      if (l.status == 'pending') pending += l.totalDays.round();
    }
    return {
      'total': total,
      'approved': approved,
      'pending': pending,
      'balance': (20 - approved).clamp(0, 9999),
    };
  }

  void _openApplySheet(BuildContext context, WidgetRef ref) {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (_) => const _ApplySheet(),
    );
  }

  Future<void> _cancel(BuildContext context, StudentLeaveItem l) async {
    final messenger = ScaffoldMessenger.of(context);
    final ok = await confirmAction(
      context,
      title: 'Cancel leave request?',
      message: 'This pending request will be marked as cancelled.',
      confirmLabel: 'Cancel request',
    );
    if (!ok) return;
    try {
      await ref.read(hrRepositoryProvider).cancelStudentLeave(l.id);
      ref.invalidate(myStudentLeavesProvider);
      if (!mounted) return;
      messenger.showSnackBar(
        const SnackBar(content: Text('Leave request cancelled.')),
      );
    } on ApiException catch (e) {
      if (!mounted) return;
      messenger.showSnackBar(SnackBar(content: Text(e.message)));
    } catch (_) {
      if (!mounted) return;
      messenger.showSnackBar(
        const SnackBar(content: Text('Could not cancel the request.')),
      );
    }
  }
}

class _Stat extends StatelessWidget {
  const _Stat({
    required this.label,
    required this.value,
    required this.icon,
    required this.color,
  });

  final String label;
  final String value;
  final IconData icon;
  final Color color;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final cs = theme.colorScheme;
    return Expanded(
      child: Card(
        margin: EdgeInsets.zero,
        child: Padding(
          padding: const EdgeInsets.symmetric(vertical: 12, horizontal: 6),
          child: Column(
            children: [
              Icon(icon, size: 18, color: color),
              const SizedBox(height: 6),
              Text(
                value,
                style: theme.textTheme.titleMedium?.copyWith(
                  fontWeight: FontWeight.w800,
                  color: color,
                ),
              ),
              const SizedBox(height: 2),
              Text(
                label,
                style: theme.textTheme.labelSmall?.copyWith(
                  color: cs.onSurfaceVariant,
                ),
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _LeaveCard extends StatelessWidget {
  const _LeaveCard({required this.l, required this.onCancel});

  final StudentLeaveItem l;
  final VoidCallback onCancel;

  @override
  Widget build(BuildContext context) {
    final days = l.totalDays.round();
    return Card(
      margin: const EdgeInsets.only(bottom: 8),
      child: ListTile(
        title: Text(
          '${_label(l.leaveType)} · $days day${days == 1 ? '' : 's'}',
          maxLines: 1,
          overflow: TextOverflow.ellipsis,
        ),
        subtitle: Text(
          l.reason.isEmpty
              ? 'Applied ${Fmt.date(l.appliedAt)}'
              : l.reason,
          maxLines: 2,
          overflow: TextOverflow.ellipsis,
        ),
        trailing: Column(
          mainAxisSize: MainAxisSize.min,
          mainAxisAlignment: MainAxisAlignment.center,
          crossAxisAlignment: CrossAxisAlignment.end,
          children: [
            StatusChip(status: l.status),
            if (l.status == 'pending') ...[
              const SizedBox(height: 2),
              TextButton(
                style: TextButton.styleFrom(
                  visualDensity: VisualDensity.compact,
                  padding: const EdgeInsets.symmetric(horizontal: 6),
                ),
                onPressed: onCancel,
                child: const Text('Cancel'),
              ),
            ],
          ],
        ),
      ),
    );
  }

  static String _label(String raw) => raw
      .replaceAll('_', ' ')
      .replaceFirstMapped(RegExp('^[a-z]'), (m) => m.group(0)!.toUpperCase());
}

class _ApplySheet extends ConsumerStatefulWidget {
  const _ApplySheet();

  @override
  ConsumerState<_ApplySheet> createState() => _ApplySheetState();
}

class _ApplySheetState extends ConsumerState<_ApplySheet> {
  final _reason = TextEditingController();
  final _contact = TextEditingController();
  final _address = TextEditingController();
  DateTime? _from;
  DateTime? _to;
  String _type = 'sick';
  String? _documentPath;
  String? _documentName;
  bool _saving = false;
  String? _error;

  /// Mirrors `StudentLeave.LEAVE_TYPE_CHOICES` (student/models.py) — the
  /// server 400s on anything else.
  static const _types = {
    'sick': 'Sick leave',
    'personal': 'Personal leave',
    'emergency': 'Emergency',
    'medical': 'Medical leave',
    'other': 'Other',
  };

  @override
  void dispose() {
    _reason.dispose();
    _contact.dispose();
    _address.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    final from = _from;
    final to = _to;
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
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      await ref
          .read(hrRepositoryProvider)
          .applyStudentLeave(
            leaveType: _type,
            fromDateIso: Fmt.isoDate(from),
            toDateIso: Fmt.isoDate(to),
            reason: _reason.text.trim(),
            contact: _contact.text.trim(),
            address: _address.text.trim(),
            documentPath: _documentPath ?? '',
          );
      ref.invalidate(myStudentLeavesProvider);
      if (!mounted) return;
      Navigator.of(context).pop();
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(const SnackBar(content: Text('Leave request submitted.')));
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _error = e.message;
        _saving = false;
      });
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _error = 'Something went wrong. Please try again.';
        _saving = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: EdgeInsets.only(
        left: 20,
        right: 20,
        bottom: MediaQuery.of(context).viewInsets.bottom + 24,
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            'Apply for leave',
            style: Theme.of(
              context,
            ).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 14),
          DropdownButtonFormField<String>(
            initialValue: _type,
            isExpanded: true,
            items: [
              for (final e in _types.entries)
                DropdownMenuItem(value: e.key, child: Text(e.value)),
            ],
            onChanged: (v) => setState(() => _type = v ?? 'sick'),
            decoration: const InputDecoration(labelText: 'Leave type'),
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
              labelText: 'Contact number (optional)',
            ),
          ),
          const SizedBox(height: 10),
          TextField(
            controller: _address,
            maxLines: 2,
            decoration: const InputDecoration(
              labelText: 'Address during leave (optional)',
              alignLabelWithHint: true,
            ),
          ),
          const SizedBox(height: 10),
          Row(
            children: [
              Expanded(
                child: OutlinedButton.icon(
                  onPressed: _pickDocument,
                  icon: const Icon(Icons.attach_file),
                  label: Text(
                    _documentName ?? 'Attach document (optional)',
                    overflow: TextOverflow.ellipsis,
                  ),
                ),
              ),
              if (_documentPath != null)
                IconButton(
                  icon: const Icon(Icons.close),
                  tooltip: 'Remove document',
                  onPressed: () => setState(() {
                    _documentPath = null;
                    _documentName = null;
                  }),
                ),
            ],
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
                  : const Text('Submit request'),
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

  Future<void> _pickDocument() async {
    final files = await FilePicker.pickFiles(
      type: FileType.custom,
      allowedExtensions: ['pdf', 'jpg', 'jpeg', 'png', 'doc', 'docx'],
    );
    if (files.isEmpty) return;
    final file = files.first;
    final path = file.path;
    if (path == null) return;
    setState(() {
      _documentPath = path;
      _documentName = file.name;
    });
  }
}