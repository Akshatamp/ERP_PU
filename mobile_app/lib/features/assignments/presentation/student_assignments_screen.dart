import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_exception.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/widgets/common.dart';
import '../../auth/presentation/auth_controller.dart';
import '../../dashboard/presentation/student_dashboard.dart';
import '../data/assignment_repository.dart';

/// The server accepts a (re)submission when the current status is
/// `not_submitted` or `reverted` (`AssignmentSubmissionSerializer.create`
/// rejects only other statuses with "already submitted").
bool canSubmitAssignment(AssignmentItem a) =>
    a.submissionStatus == 'not_submitted' || a.submissionStatus == 'reverted';

/// Student assignments tab: pending/submitted/graded filter chips, tap
/// opens detail + submit sheet.
class StudentAssignmentsScreen extends ConsumerStatefulWidget {
  const StudentAssignmentsScreen({super.key});

  @override
  ConsumerState<StudentAssignmentsScreen> createState() =>
      _StudentAssignmentsScreenState();
}

class _StudentAssignmentsScreenState
    extends ConsumerState<StudentAssignmentsScreen> {
  String _filter = 'all';
  String? _subject;
  String? _type;

  @override
  Widget build(BuildContext context) {
    final assignments = ref.watch(myAssignmentsProvider);
    return Scaffold(
      appBar: AppBar(
        title: const Text('Assignments'),
        actions: [
          IconButton(
            icon: const Icon(Icons.refresh),
            onPressed: () => ref.invalidate(myAssignmentsProvider),
          ),
        ],
      ),
      body: assignments.when(
        skipLoadingOnReload: true,
        skipLoadingOnRefresh: true,
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (e, _) => ListView(
          children: [
            const SizedBox(height: 80),
            ErrorRetryView.fromException(
              ApiException.from(e),
              onRetry: () async => ref.invalidate(myAssignmentsProvider),
            ),
          ],
        ),
        data: (list) {
          final subjects = _subjects(list);
          final types = _types(list);
          List<AssignmentItem> filtered;
          switch (_filter) {
            case 'pending':
              filtered = list
                  .where(
                    (a) =>
                        a.submissionStatus == 'not_submitted' ||
                        a.submissionStatus == 'reverted',
                  )
                  .toList();
              break;
            case 'submitted':
              filtered = list
                  .where((a) => a.submissionStatus == 'submitted')
                  .toList();
              break;
            case 'late':
              filtered = list
                  .where((a) => a.submissionStatus == 'late')
                  .toList();
              break;
            case 'graded':
              filtered = list
                  .where((a) => a.submissionStatus == 'evaluated')
                  .toList();
              break;
            default:
              filtered = list;
          }
          filtered = filtered
              .where(
                (a) =>
                    (_subject == null || a.subjectCode == _subject) &&
                    (_type == null || a.type == _type),
              )
              .toList();
          final showBar = subjects.isNotEmpty || types.isNotEmpty;
          return Column(
            children: [
              Padding(
                padding: const EdgeInsets.fromLTRB(12, 8, 12, 4),
                child: FilterChips<String>(
                  choices: const {
                    'all': 'All',
                    'pending': 'Pending',
                    'submitted': 'Submitted',
                    'late': 'Late',
                    'graded': 'Graded',
                  },
                  selected: _filter,
                  onSelected: (v) => setState(() => _filter = v),
                ),
              ),
              if (showBar)
                Padding(
                  padding: const EdgeInsets.fromLTRB(12, 4, 12, 0),
                  child: FilterBar(
                    children: [
                      if (subjects.isNotEmpty)
                        DropdownButtonFormField<String?>(
                          initialValue: _subject,
                          isExpanded: true,
                          items: [
                            const DropdownMenuItem(
                              value: null,
                              child: Text('All subjects'),
                            ),
                            for (final s in subjects)
                              DropdownMenuItem(
                                value: s.$1,
                                child: Text(s.$2, overflow: TextOverflow.ellipsis),
                              ),
                          ],
                          onChanged: (v) => setState(() => _subject = v),
                          decoration: const InputDecoration(labelText: 'Subject'),
                        ),
                      if (types.isNotEmpty)
                        DropdownButtonFormField<String?>(
                          initialValue: _type,
                          isExpanded: true,
                          items: [
                            const DropdownMenuItem(
                              value: null,
                              child: Text('All types'),
                            ),
                            for (final t in _typeChoices.entries)
                              if (types.contains(t.key))
                                DropdownMenuItem(
                                  value: t.key,
                                  child: Text(t.value),
                                ),
                          ],
                          onChanged: (v) => setState(() => _type = v),
                          decoration: const InputDecoration(labelText: 'Type'),
                        ),
                    ],
                  ),
                ),
              Expanded(
                child: filtered.isEmpty
                    ? ListView(
                        children: const [
                          SizedBox(height: 120),
                          EmptyView(
                            icon: Icons.assignment_outlined,
                            message: 'Nothing here — you are all caught up!',
                          ),
                        ],
                      )
                    : ListView.separated(
                        padding: const EdgeInsets.all(12),
                        itemCount: filtered.length,
                        separatorBuilder: (_, _) => const SizedBox(height: 8),
                        itemBuilder: (context, i) => _AssignmentCard(
                          item: filtered[i],
                          onTap: () => _openDetail(filtered[i]),
                        ),
                      ),
              ),
            ],
          );
        },
      ),
    );
  }

  void _openDetail(AssignmentItem a) {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (_) => _AssignmentDetailSheet(assignment: a),
    );
  }

  static const _typeChoices = {
    'homework': 'Homework',
    'lab': 'Lab',
    'project': 'Project',
    'presentation': 'Presentation',
    'quiz': 'Quiz',
    'other': 'Other',
    'classwork': 'Classwork',
    'research': 'Research',
  };

  static List<(String, String)> _subjects(List<AssignmentItem> list) {
    final seen = <String>{};
    final out = <(String, String)>[];
    for (final a in list) {
      if (a.subjectCode.isNotEmpty && seen.add(a.subjectCode)) {
        out.add((
          a.subjectCode,
          a.subjectName.isEmpty
              ? a.subjectCode
              : '${a.subjectCode} · ${a.subjectName}',
        ));
      }
    }
    out.sort((a, b) => a.$2.compareTo(b.$2));
    return out;
  }

  static List<String> _types(List<AssignmentItem> list) {
    final seen = <String>{};
    for (final a in list) {
      if (a.type.isNotEmpty) seen.add(a.type);
    }
    final out = seen.toList();
    out.sort();
    return out;
  }
}

/// Assignment row card.
class _AssignmentCard extends StatelessWidget {
  const _AssignmentCard({required this.item, required this.onTap});

  final AssignmentItem item;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final due = Fmt.tryParse(item.dueDate);
    final overdue =
        due != null &&
        due.isBefore(DateTime.now()) &&
        item.submissionStatus == 'not_submitted';
    return Card(
      margin: EdgeInsets.zero,
      child: InkWell(
        borderRadius: BorderRadius.circular(14),
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Expanded(
                    child: Text(
                      item.title,
                      style: theme.textTheme.titleSmall?.copyWith(
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                  ),
                  StatusChip(status: item.submissionStatus),
                ],
              ),
              const SizedBox(height: 4),
              Text(
                '${assignmentTypeLabel(item.type)} · ${item.subjectCode} · ${item.subjectName}',
                style: theme.textTheme.bodySmall?.copyWith(
                  color: theme.colorScheme.onSurfaceVariant,
                ),
              ),
              const SizedBox(height: 8),
              Row(
                children: [
                  Icon(
                    Icons.event_outlined,
                    size: 14,
                    color: overdue ? theme.colorScheme.error : null,
                  ),
                  const SizedBox(width: 4),
                  Text(
                    'Due ${Fmt.date(item.dueDate)}',
                    style: theme.textTheme.bodySmall?.copyWith(
                      color: overdue ? theme.colorScheme.error : null,
                      fontWeight: overdue ? FontWeight.w700 : FontWeight.w400,
                    ),
                  ),
                  const Spacer(),
                  if (item.marksObtained != null)
                    Text(
                      '${Fmt.marks(item.marksObtained!)} / ${Fmt.marks(item.maxMarks)}',
                      style: theme.textTheme.labelMedium?.copyWith(
                        fontWeight: FontWeight.w700,
                        color: theme.colorScheme.primary,
                      ),
                    ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// Detail + submit bottom sheet.
class _AssignmentDetailSheet extends ConsumerStatefulWidget {
  const _AssignmentDetailSheet({required this.assignment});

  final AssignmentItem assignment;

  @override
  ConsumerState<_AssignmentDetailSheet> createState() =>
      _AssignmentDetailSheetState();
}

class _AssignmentDetailSheetState
    extends ConsumerState<_AssignmentDetailSheet> {
  final _text = TextEditingController();
  String? _filePath;
  String? _fileName;
  bool _submitting = false;
  String? _error;

  @override
  void dispose() {
    _text.dispose();
    super.dispose();
  }

  Future<void> _pickFile() async {
    final files = await FilePicker.pickFiles(
      type: FileType.custom,
      allowedExtensions: ['pdf', 'doc', 'docx', 'zip'],
    );
    if (files.isEmpty) return;
    final file = files.first;
    final path = file.path;
    if (path != null) {
      setState(() {
        _filePath = path;
        _fileName = file.name;
      });
    }
  }

  Future<void> _submit() async {
    final a = widget.assignment;
    if (_text.text.trim().isEmpty && _filePath == null) {
      setState(() => _error = 'Add your answer text or attach a file.');
      return;
    }
    final user = ref.read(authUserProvider);
    final pk = user?.studentProfile?.id;
    if (pk == null) {
      setState(() => _error = 'No student profile found.');
      return;
    }
    setState(() {
      _submitting = true;
      _error = null;
    });
    try {
      await ref
          .read(assignmentRepositoryProvider)
          .submit(
            assignmentId: a.id,
            studentPk: pk,
            text: _text.text.trim(),
            filePath: _filePath,
          );
      ref.invalidate(myAssignmentsProvider);
      ref.invalidate(pendingAssignmentsProvider);
      if (!mounted) return;
      Navigator.of(context).pop();
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(const SnackBar(content: Text('Assignment submitted.')));
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _error = e.message;
        _submitting = false;
      });
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _error = 'Submission failed. Please try again.';
        _submitting = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final a = widget.assignment;
    final theme = Theme.of(context);
    final canSubmit = canSubmitAssignment(a);
    return Padding(
      padding: EdgeInsets.only(
        left: 20,
        right: 20,
        bottom: MediaQuery.of(context).viewInsets.bottom + 24,
      ),
      child: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    a.title,
                    style: theme.textTheme.titleMedium?.copyWith(
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ),
                StatusChip(status: a.submissionStatus),
              ],
            ),
            const SizedBox(height: 4),
            Text(
              '${a.subjectCode} · ${a.subjectName} · due ${Fmt.date(a.dueDate)}',
              style: theme.textTheme.bodySmall?.copyWith(
                color: theme.colorScheme.onSurfaceVariant,
              ),
            ),
            const SizedBox(height: 12),
            Text(a.description, style: theme.textTheme.bodyMedium),
            if (a.attachmentUrl != null && a.attachmentUrl!.isNotEmpty) ...[
              const SizedBox(height: 8),
              Text(
                'An attachment was provided on the web portal.',
                style: theme.textTheme.bodySmall?.copyWith(
                  color: theme.colorScheme.onSurfaceVariant,
                ),
              ),
            ],
            if (a.submissionStatus == 'evaluated') ...[
              const SizedBox(height: 14),
              Card(
                margin: EdgeInsets.zero,
                color: theme.colorScheme.primaryContainer.withValues(
                  alpha: 0.4,
                ),
                child: Padding(
                  padding: const EdgeInsets.all(12),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'Grade: ${Fmt.marks(a.marksObtained ?? 0)} / ${Fmt.marks(a.maxMarks)}',
                        style: theme.textTheme.titleSmall?.copyWith(
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                      if (a.feedback.isNotEmpty) ...[
                        const SizedBox(height: 4),
                        Text('Feedback: ${a.feedback}'),
                      ],
                    ],
                  ),
                ),
              ),
            ] else if (canSubmit) ...[
              const SizedBox(height: 14),
              TextField(
                controller: _text,
                maxLines: 4,
                decoration: const InputDecoration(
                  labelText: 'Your answer',
                  alignLabelWithHint: true,
                ),
              ),
              const SizedBox(height: 10),
              Row(
                children: [
                  OutlinedButton.icon(
                    onPressed: _pickFile,
                    icon: const Icon(Icons.attach_file),
                    label: Text(_fileName ?? 'Attach (pdf/doc/zip)'),
                  ),
                  if (_filePath != null)
                    IconButton(
                      icon: const Icon(Icons.close),
                      onPressed: () => setState(() => _filePath = null),
                    ),
                ],
              ),
            ],
            if (_error != null) ...[
              const SizedBox(height: 10),
              InlineError(message: _error!),
            ],
            if (canSubmit) ...[
              const SizedBox(height: 16),
              SizedBox(
                width: double.infinity,
                child: FilledButton(
                  onPressed: _submitting ? null : _submit,
                  child: _submitting
                      ? const SizedBox(
                          width: 18,
                          height: 18,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        )
                      : const Text('Submit assignment'),
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }
}
