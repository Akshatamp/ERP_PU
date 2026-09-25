import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_exception.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/widgets/common.dart';
import '../../academic/data/academic_repository.dart';
import '../data/assignment_repository.dart';

/// Faculty assignments tab: list, create, edit, delete, grade submissions.
class FacultyAssignmentsScreen extends ConsumerStatefulWidget {
  const FacultyAssignmentsScreen({super.key});

  @override
  ConsumerState<FacultyAssignmentsScreen> createState() =>
      _FacultyAssignmentsScreenState();
}

class _FacultyAssignmentsScreenState
    extends ConsumerState<FacultyAssignmentsScreen> {
  String _status = '';
  String? _subject;
  String? _type;

  Future<void> _delete(AssignmentItem a) async {
    final ok = await confirmAction(
      context,
      title: 'Delete "${a.title}"?',
      message:
          'The assignment and all its submissions will be removed. '
          'This cannot be undone.',
    );
    if (!ok || !mounted) return;
    try {
      await ref.read(assignmentRepositoryProvider).deleteAssignment(a.id);
      ref.invalidate(facultyAssignmentsProvider);
      if (!mounted) return;
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(const SnackBar(content: Text('Assignment deleted.')));
    } on ApiException catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(SnackBar(content: Text(e.message)));
    }
  }

  void _openForm([AssignmentItem? existing]) {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (_) => DraggableScrollableSheet(
        expand: false,
        initialChildSize: 0.9,
        builder: (_, controller) =>
            _FormSheet(scrollController: controller, existing: existing),
      ),
    );
  }

  void _openSubmissions(AssignmentItem a) {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (_) => DraggableScrollableSheet(
        expand: false,
        initialChildSize: 0.85,
        builder: (context, controller) =>
            _SubmissionsSheet(assignment: a, scrollController: controller),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final assignments = ref.watch(facultyAssignmentsProvider);
    return Scaffold(
      appBar: AppBar(
        title: const Text('Assignments'),
        actions: [
          IconButton(
            tooltip: 'New assignment',
            icon: const Icon(Icons.add),
            onPressed: () => _openForm(),
          ),
          IconButton(
            icon: const Icon(Icons.refresh),
            onPressed: () => ref.invalidate(facultyAssignmentsProvider),
          ),
        ],
      ),
      body: assignments.when(
        // Reloads (after a save/delete) keep the old list visible while
        // refetching — no blank screen + spinner.
        skipLoadingOnReload: true,
        skipLoadingOnRefresh: true,
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (e, _) => ListView(
          children: [
            const SizedBox(height: 80),
            ErrorRetryView.fromException(
              ApiException.from(e),
              onRetry: () async => ref.invalidate(facultyAssignmentsProvider),
            ),
          ],
        ),
        data: (list) {
          final subjects = _subjects(list);
          final types = _types(list);
          final filtered = list.where((a) {
            if (_status.isNotEmpty && a.status != _status) return false;
            if (_subject != null && a.subjectCode != _subject) return false;
            if (_type != null && a.type != _type) return false;
            return true;
          }).toList();
          final showBar = subjects.isNotEmpty || types.isNotEmpty;
          return Column(
            children: [
              Padding(
                padding: const EdgeInsets.fromLTRB(12, 10, 12, 4),
                child: FilterChips<String>(
                  choices: const {
                    '': 'All',
                    'draft': 'Draft',
                    'published': 'Published',
                    'closed': 'Closed',
                  },
                  selected: _status,
                  onSelected: (s) => setState(() => _status = s),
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
                                child: Text(
                                  s.$2,
                                  overflow: TextOverflow.ellipsis,
                                ),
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
                            for (final t in types)
                              DropdownMenuItem(
                                value: t,
                                child: Text(
                                  assignmentTypeLabel(t),
                                  overflow: TextOverflow.ellipsis,
                                ),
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
                        children: [
                          SizedBox(height: _status.isEmpty ? 120 : 60),
                          EmptyView(
                            icon: Icons.assignment_outlined,
                            message: _status.isEmpty
                                ? 'No assignments yet — tap + to create one.'
                                : 'No ${_status.replaceAll('_', ' ')} assignments.',
                          ),
                        ],
                      )
                    : RefreshIndicator(
                        onRefresh: () async =>
                            ref.invalidate(facultyAssignmentsProvider),
                        child: ListView.separated(
                          padding: const EdgeInsets.fromLTRB(12, 4, 12, 12),
                          itemCount: filtered.length,
                          separatorBuilder: (_, _) => const SizedBox(height: 4),
                          itemBuilder: (context, i) {
                            final a = filtered[i];
                            return Card(
                              margin: EdgeInsets.zero,
                              child: ListTile(
                                title: Text(
                                  a.title,
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                ),
                                subtitle: Text(
                                  '${a.subjectCode} · ${a.sectionName} · '
                                  'due ${Fmt.date(a.dueDate)} · '
                                  '${a.totalSubmissions} submissions',
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                ),
                                trailing: Row(
                                  mainAxisSize: MainAxisSize.min,
                                  children: [
                                    StatusChip(status: a.status),
                                    PopupMenuButton<String>(
                                      tooltip: 'Actions',
                                      icon: const Icon(Icons.more_vert),
                                      onSelected: (action) {
                                        if (action == 'edit') _openForm(a);
                                        if (action == 'delete') _delete(a);
                                      },
                                      itemBuilder: (context) {
                                        final cs = Theme.of(context).colorScheme;
                                        return [
                                        const PopupMenuItem(
                                          value: 'edit',
                                          child: ListTile(
                                            leading: Icon(Icons.edit_outlined),
                                            title: Text('Edit'),
                                          ),
                                        ),
                                        PopupMenuItem(
                                          value: 'delete',
                                          child: ListTile(
                                            leading: Icon(
                                              Icons.delete_outline,
                                              color: cs.error,
                                            ),
                                            title: Text(
                                              'Delete',
                                              style: TextStyle(
                                                color: cs.error,
                                              ),
                                            ),
                                          ),
                                        ),
                                      ];
                                      },
                                    ),
                                  ],
                                ),
                                onTap: () => _openSubmissions(a),
                              ),
                            );
                          },
                        ),
                      ),
              ),
            ],
          );
        },
      ),
    );
  }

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

/// Grading sheet: list submissions, evaluate with marks + feedback.
class _SubmissionsSheet extends ConsumerStatefulWidget {
  const _SubmissionsSheet({
    required this.assignment,
    required this.scrollController,
  });

  final AssignmentItem assignment;
  final ScrollController? scrollController;

  @override
  ConsumerState<_SubmissionsSheet> createState() => _SubmissionsSheetState();
}

class _SubmissionsSheetState extends ConsumerState<_SubmissionsSheet> {
  List<SubmissionItem>? _submissions;
  String? _error;
  bool _loading = true;

  /// Submission ids currently downloading their attached document.
  final Set<int> _opening = {};

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final subs = await ref
          .read(assignmentRepositoryProvider)
          .submissions(widget.assignment.id);
      if (!mounted) return;
      setState(() {
        _submissions = subs;
        _loading = false;
      });
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _error = e.message;
        _loading = false;
      });
    }
  }

  Future<void> _evaluate(SubmissionItem s) async {
    final result = await showModalBottomSheet<({String marks, String feedback})>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (context) => _GradeFormSheet(
        studentName: s.studentName,
        initialMarks: s.marks?.toString() ?? '',
        initialFeedback: s.feedback,
        maxMarks: widget.assignment.maxMarks,
      ),
    );
    if (result == null || !mounted) return;
    final marks = double.tryParse(result.marks) ?? -1;
    try {
      await ref
          .read(assignmentRepositoryProvider)
          .evaluate(submissionId: s.id, marks: marks, feedback: result.feedback);
      await _load();
    } on ApiException catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(SnackBar(content: Text(e.message)));
    }
  }

  Future<void> _openAttachment(SubmissionItem s) async {
    setState(() => _opening.add(s.id));
    try {
      await ref.read(assignmentRepositoryProvider).openSubmission(s);
    } on ApiException catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(SnackBar(content: Text(e.message)));
    } finally {
      if (mounted) setState(() => _opening.remove(s.id));
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return ListView(
      controller: widget.scrollController,
      padding: const EdgeInsets.fromLTRB(16, 0, 16, 24),
      children: [
        Text(
          widget.assignment.title,
          style: theme.textTheme.titleMedium?.copyWith(
            fontWeight: FontWeight.w700,
          ),
        ),
        Text(
          '${widget.assignment.totalSubmissions} submissions · '
          'max ${Fmt.marks(widget.assignment.maxMarks)}',
          style: theme.textTheme.bodySmall?.copyWith(
            color: theme.colorScheme.onSurfaceVariant,
          ),
        ),
        const SizedBox(height: 12),
        if (_loading)
          const Padding(
            padding: EdgeInsets.all(32),
            child: Center(child: CircularProgressIndicator()),
          )
        else if (_error != null)
          ErrorRetryView(message: _error, onRetry: _load)
        else if (_submissions == null || _submissions!.isEmpty)
          const EmptyView(
            icon: Icons.inbox_outlined,
            message: 'No submissions yet.',
          )
        else
          ..._submissions!.map(
            (s) => Card(
              margin: const EdgeInsets.only(bottom: 8),
              child: ListTile(
                title: Text(s.studentName),
                subtitle: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text('${s.studentId} · ${Fmt.date(s.submittedAt)}'),
                    if (s.attachmentUrl != null)
                      InkWell(
                        onTap: _opening.contains(s.id)
                            ? null
                            : () => _openAttachment(s),
                        borderRadius: BorderRadius.circular(6),
                        child: Padding(
                          padding: const EdgeInsets.only(top: 6),
                          child: Row(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              if (_opening.contains(s.id))
                                const SizedBox(
                                  width: 14,
                                  height: 14,
                                  child: CircularProgressIndicator(
                                    strokeWidth: 2,
                                  ),
                                )
                              else
                                Icon(
                                  Icons.attach_file,
                                  size: 16,
                                  color: theme.colorScheme.primary,
                                ),
                              const SizedBox(width: 4),
                              Text(
                                _opening.contains(s.id)
                                    ? 'Opening…'
                                    : 'Open attached document',
                                style: theme.textTheme.bodySmall?.copyWith(
                                  color: theme.colorScheme.primary,
                                  fontWeight: FontWeight.w600,
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                  ],
                ),
                trailing: FilledButton.tonal(
                  onPressed: s.marks == null ? () => _evaluate(s) : null,
                  child: Text(
                    s.marks == null
                        ? 'Grade'
                        : '${Fmt.marks(s.marks!)}/${Fmt.marks(widget.assignment.maxMarks)}',
                  ),
                ),
              ),
            ),
          ),
      ],
    );
  }
}

/// Marks + feedback form for one submission. Owns its text controllers so
/// they are disposed with the sheet's element (after the pop transition),
/// never mid-animation — disposing them while the TextFields are detached but
/// still animating out throws the "wrong build scope" framework assert.
class _GradeFormSheet extends StatefulWidget {
  const _GradeFormSheet({
    required this.studentName,
    required this.initialMarks,
    required this.initialFeedback,
    required this.maxMarks,
  });

  final String studentName;
  final String initialMarks;
  final String initialFeedback;
  final double maxMarks;

  @override
  State<_GradeFormSheet> createState() => _GradeFormSheetState();
}

class _GradeFormSheetState extends State<_GradeFormSheet> {
  late final TextEditingController _marks;
  late final TextEditingController _feedback;

  @override
  void initState() {
    super.initState();
    _marks = TextEditingController(text: widget.initialMarks);
    _feedback = TextEditingController(text: widget.initialFeedback);
  }

  @override
  void dispose() {
    _marks.dispose();
    _feedback.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return SingleChildScrollView(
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
            'Grade ${widget.studentName}',
            style: Theme.of(
              context,
            ).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 12),
          TextField(
            controller: _marks,
            keyboardType: TextInputType.number,
            decoration: InputDecoration(
              labelText: 'Marks (out of ${Fmt.marks(widget.maxMarks)})',
            ),
          ),
          const SizedBox(height: 10),
          TextField(
            controller: _feedback,
            maxLines: 3,
            decoration: const InputDecoration(
              labelText: 'Feedback',
              alignLabelWithHint: true,
            ),
          ),
          const SizedBox(height: 14),
          SizedBox(
            width: double.infinity,
            child: FilledButton(
              onPressed: () => Navigator.of(context).pop(
                (marks: _marks.text, feedback: _feedback.text),
              ),
              child: const Text('Save grade'),
            ),
          ),
        ],
      ),
    );
  }
}

/// Create + edit form (multipart; optional attachment on create).
class _FormSheet extends ConsumerStatefulWidget {
  const _FormSheet({this.scrollController, this.existing});

  final ScrollController? scrollController;
  final AssignmentItem? existing;

  @override
  ConsumerState<_FormSheet> createState() => _FormSheetState();
}

class _FormSheetState extends ConsumerState<_FormSheet> {
  final _title = TextEditingController();
  final _description = TextEditingController();
  final _maxMarks = TextEditingController(text: '100');
  FacultyAllocation? _allocation;
  int? _yearId;
  int? _sectionId;
  int? _subjectId;
  String _type = 'homework';
  String _status = 'published';
  DateTime? _due;
  String? _filePath;
  String? _fileName;
  bool _saving = false;
  String? _error;

  static const _types = {
    'homework': 'Homework',
    'lab': 'Lab',
    'project': 'Project',
    'presentation': 'Presentation',
    'quiz': 'Quiz',
    'other': 'Other',
  };

  static const _statuses = {
    'draft': 'Draft',
    'published': 'Published',
    'closed': 'Closed',
  };

  bool get _editing => widget.existing != null;

  @override
  void initState() {
    super.initState();
    final a = widget.existing;
    if (a != null) {
      _title.text = a.title;
      _description.text = a.description;
      _maxMarks.text = Fmt.marks(a.maxMarks);
      _type = _types.containsKey(a.type) ? a.type : 'homework';
      _status = a.status;
      _due = Fmt.tryParse(a.dueDate);
    }
  }

  @override
  void dispose() {
    _title.dispose();
    _description.dispose();
    _maxMarks.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    final alloc = _allocation;
    final due = _due;
    if (_title.text.trim().isEmpty) {
      setState(() => _error = 'Title is required.');
      return;
    }
    if (!_editing && alloc == null) {
      setState(() => _error = 'Pick a subject allocation.');
      return;
    }
    if (due == null) {
      setState(() => _error = 'Pick a due date.');
      return;
    }
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      final dueIso = '${Fmt.isoDate(due)}T23:59:00';
      if (_editing) {
        await ref
            .read(assignmentRepositoryProvider)
            .updateAssignment(
              id: widget.existing!.id,
              title: _title.text.trim(),
              description: _description.text.trim(),
              type: _type,
              maxMarks: double.tryParse(_maxMarks.text) ?? 100,
              dueDateIso: dueIso,
              publish: _status != 'draft',
              status: _status,
              filePath: _filePath,
            );
        ref.invalidate(facultyAssignmentsProvider);
        if (!mounted) return;
        Navigator.of(context).pop();
        ScaffoldMessenger.of(
          context,
        ).showSnackBar(const SnackBar(content: Text('Assignment updated.')));
      } else {
        await ref
            .read(assignmentRepositoryProvider)
            .createAssignment(
              title: _title.text.trim(),
              description: _description.text.trim(),
              courseSubjectId: alloc!.courseSubjectId,
              sectionId: alloc.sectionId,
              academicYearId: alloc.academicYearId,
              type: _type,
              maxMarks: double.tryParse(_maxMarks.text) ?? 100,
              dueDateIso: dueIso,
              filePath: _filePath,
              publish: _status != 'draft',
            );
        ref.invalidate(facultyAssignmentsProvider);
        if (!mounted) return;
        Navigator.of(context).pop();
        ScaffoldMessenger.of(
          context,
        ).showSnackBar(const SnackBar(content: Text('Assignment created.')));
      }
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
    final allocationsAsync = ref.watch(myAllocationsProvider);
    final existing = widget.existing;
    return ListView(
      controller: widget.scrollController,
      padding: const EdgeInsets.fromLTRB(20, 0, 20, 32),
      children: [
        Text(
          _editing ? 'Edit assignment' : 'New assignment',
          style: Theme.of(
            context,
          ).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700),
        ),
        const SizedBox(height: 14),
        if (_editing)
          Card(
            margin: EdgeInsets.zero,
            color: Theme.of(
              context,
            ).colorScheme.surfaceContainerHighest.withValues(alpha: 0.4),
            child: Padding(
              padding: const EdgeInsets.all(12),
              child: Row(
                children: [
                  const Icon(Icons.school_outlined, size: 18),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      '${existing!.subjectCode} · ${existing.sectionName} '
                      '(${existing.subjectName})',
                      style: Theme.of(context).textTheme.bodySmall,
                      overflow: TextOverflow.ellipsis,
                    ),
                  ),
                  Text(
                    'subject fixed',
                    style: Theme.of(context).textTheme.labelSmall?.copyWith(
                      color: Theme.of(context).colorScheme.onSurfaceVariant,
                    ),
                  ),
                ],
              ),
            ),
          )
        else
          allocationsAsync.when(
            loading: () => const InlineSkeleton(height: 56),
            error: (e, _) =>
                const InlineError(message: 'Could not load your allocations.'),
            data: (allocs) {
              // Year → Section → Subject cascade, still resolved back to a
              // single allocation for the create payload.
              final years = <({int id, String label})>[];
              for (final a in allocs) {
                final id = a.courseYearId ?? a.academicYearId;
                if (id != 0 && !years.any((y) => y.id == id)) {
                  final label = a.yearLabel.trim().isEmpty
                      ? (a.academicYearYear?.trim().isNotEmpty ?? false
                            ? a.academicYearYear!.trim()
                            : 'AY ${a.academicYearId}')
                      : a.yearLabel;
                  years.add((id: id, label: label));
                }
              }
              final yearAllocs = _yearId == null
                  ? allocs
                  : allocs
                        .where((a) => (a.courseYearId ?? a.academicYearId) == _yearId)
                        .toList();
              final sections = <({int id, String name})>[];
              for (final a in yearAllocs) {
                if (!sections.any((s) => s.id == a.sectionId)) {
                  sections.add((id: a.sectionId, name: a.sectionName));
                }
              }
              final sectionAllocs = _sectionId == null
                  ? yearAllocs
                  : yearAllocs.where((a) => a.sectionId == _sectionId).toList();
              final subjects = <({int id, String code, String name})>[];
              for (final a in sectionAllocs) {
                if (!subjects.any((s) => s.id == a.courseSubjectId)) {
                  subjects.add((
                    id: a.courseSubjectId,
                    code: a.subjectCode,
                    name: a.subjectName,
                  ));
                }
              }
              return Column(
                children: [
                  DropdownButtonFormField<int>(
                    initialValue: _yearId,
                    isExpanded: true,
                    items: [
                      for (final y in years)
                        DropdownMenuItem(
                          value: y.id,
                          child: Text(
                            y.label,
                            overflow: TextOverflow.ellipsis,
                          ),
                        ),
                    ],
                    onChanged: years.isEmpty
                        ? null
                        : (v) => setState(() {
                              _yearId = v;
                              _sectionId = null;
                              _subjectId = null;
                              _allocation = null;
                            }),
                    decoration: const InputDecoration(labelText: 'Year'),
                  ),
                  const SizedBox(height: 10),
                  DropdownButtonFormField<int>(
                    initialValue: _sectionId,
                    isExpanded: true,
                    items: [
                      for (final s in sections)
                        DropdownMenuItem(
                          value: s.id,
                          child: Text(s.name, overflow: TextOverflow.ellipsis),
                        ),
                    ],
                    onChanged: _yearId == null || sections.isEmpty
                        ? null
                        : (v) => setState(() {
                              _sectionId = v;
                              _subjectId = null;
                              _allocation = null;
                            }),
                    decoration: const InputDecoration(labelText: 'Section'),
                  ),
                  const SizedBox(height: 10),
                  DropdownButtonFormField<int>(
                    initialValue: _subjectId,
                    isExpanded: true,
                    items: [
                      for (final s in subjects)
                        DropdownMenuItem(
                          value: s.id,
                          child: Text(
                            '${s.code} · ${s.name}',
                            overflow: TextOverflow.ellipsis,
                          ),
                        ),
                    ],
                    onChanged: _sectionId == null || subjects.isEmpty
                        ? null
                        : (v) => setState(() {
                              _subjectId = v;
                              for (final a in sectionAllocs) {
                                if (a.courseSubjectId == v) {
                                  _allocation = a;
                                  break;
                                }
                              }
                            }),
                    decoration: const InputDecoration(labelText: 'Subject'),
                  ),
                ],
              );
            },
          ),
        const SizedBox(height: 10),
        TextField(
          controller: _title,
          decoration: const InputDecoration(labelText: 'Title'),
        ),
        const SizedBox(height: 10),
        TextField(
          controller: _description,
          maxLines: 3,
          decoration: const InputDecoration(
            labelText: 'Description',
            alignLabelWithHint: true,
          ),
        ),
        const SizedBox(height: 10),
        Row(
          children: [
            Expanded(
              child: DropdownButtonFormField<String>(
                initialValue: _type,
                isExpanded: true,
                items: [
                  for (final e in _types.entries)
                    DropdownMenuItem(value: e.key, child: Text(e.value)),
                ],
                onChanged: (v) => _type = v ?? 'homework',
                decoration: const InputDecoration(labelText: 'Type'),
              ),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: TextField(
                controller: _maxMarks,
                keyboardType: TextInputType.number,
                decoration: const InputDecoration(labelText: 'Max marks'),
              ),
            ),
          ],
        ),
        const SizedBox(height: 10),
        DropdownButtonFormField<String>(
          initialValue: _status,
          isExpanded: true,
          items: [
            for (final e in _statuses.entries)
              DropdownMenuItem(value: e.key, child: Text(e.value)),
          ],
          onChanged: (v) => _status = v ?? 'published',
          decoration: const InputDecoration(labelText: 'Status'),
        ),
        const SizedBox(height: 10),
        ListTile(
          contentPadding: EdgeInsets.zero,
          leading: const Icon(Icons.event_outlined),
          title: Text(_due == null ? 'Pick due date' : 'Due ${Fmt.date(_due)}'),
          onTap: () async {
            final picked = await showDatePicker(
              context: context,
              initialDate: _due ?? DateTime.now().add(const Duration(days: 7)),
              firstDate: DateTime.now().subtract(const Duration(days: 365)),
              lastDate: DateTime.now().add(const Duration(days: 365)),
            );
            if (picked != null) setState(() => _due = picked);
          },
        ),
        Row(
          children: [
            Expanded(
              child: OutlinedButton.icon(
                onPressed: () async {
                  final files = await FilePicker.pickFiles(
                    type: FileType.custom,
                    allowedExtensions: ['pdf', 'doc', 'docx', 'zip'],
                  );
                  if (files.isNotEmpty) {
                    setState(() {
                      _filePath = files.first.path;
                      _fileName = files.first.name;
                    });
                  }
                },
                icon: const Icon(Icons.attach_file),
                label: Text(
                  _editing
                      ? (_fileName ?? 'Replace attachment (optional)')
                      : (_fileName ?? 'Attach brief (optional)'),
                ),
              ),
            ),
            if (_filePath != null)
              IconButton(
                icon: const Icon(Icons.close),
                onPressed: () => setState(() {
                  _filePath = null;
                  _fileName = null;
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
          child: FilledButton.icon(
            onPressed: _saving ? null : _save,
            icon: _saving
                ? const SizedBox(
                    width: 16,
                    height: 16,
                    child: CircularProgressIndicator(strokeWidth: 2),
                  )
                : Icon(_editing ? Icons.save_outlined : Icons.publish_outlined),
            label: Text(_editing ? 'Save changes' : 'Create & publish'),
          ),
        ),
      ],
    );
  }
}
