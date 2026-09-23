import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_exception.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/widgets/common.dart';
import '../../academic/data/academic_repository.dart';
import '../data/attendance_repository.dart';

/// Attendance marking for faculty: pick section → subject → date, load
/// roster, toggle statuses, save (submitted).
class AttendanceMarkScreen extends ConsumerStatefulWidget {
  const AttendanceMarkScreen({super.key});

  @override
  ConsumerState<AttendanceMarkScreen> createState() =>
      _AttendanceMarkScreenState();
}

class _AttendanceMarkScreenState extends ConsumerState<AttendanceMarkScreen> {
  // Selection state.
  AllocatedSection? _section;
  FacultyAllocation? _subject;
  DateTime _date = DateTime.now();

  // Loaded roster/session state.
  List<FacultyAllocation> _subjects = [];
  List<_RosterRow> _rows = [];
  int? _sessionId;
  bool _loading = false;
  bool _saving = false;
  String? _error;

  Future<void> _loadSubjects(AllocatedSection section) async {
    setState(() {
      _section = section;
      _subject = null;
      _rows = [];
      _sessionId = null;
    });
    try {
      final all = await ref.read(academicRepositoryProvider).myAllocations();
      if (!mounted) return;
      setState(() {
        _subjects = all.where((a) => a.sectionId == section.id).toList();
      });
    } on ApiException {
      if (!mounted) return;
      setState(() => _subjects = []);
    }
  }

  Future<void> _loadRoster() async {
    final section = _section;
    final subject = _subject;
    if (section == null) {
      setState(() => _error = 'Pick a section first.');
      return;
    }
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final repo = ref.read(attendanceRepositoryProvider);
      final roster = await repo.roster(section.id);
      final session = await repo.findSession(
        sectionId: section.id,
        date: _date,
        courseSubjectId: subject?.courseSubjectId,
      );
      if (!mounted) return;
      final saved = session?.records ?? const {};
      setState(() {
        _sessionId = session?.id;
        _rows = [
          for (final s in roster)
            _RosterRow(
              student: s,
              status: saved[s.id]?.status ?? 'present',
              remarks: saved[s.id]?.remarks,
              savedStatus: saved[s.id]?.status,
            ),
        ];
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

  Future<void> _save() async {
    final section = _section;
    final subject = _subject;
    if (section == null || _rows.isEmpty) return;
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      final repo = ref.read(attendanceRepositoryProvider);
      // Sessions must live under the SECTION's own academic year — the
      // global "current" year can differ from where the section's data
      // lives, and summaries queried with the section's year would then
      // miss these sessions. Await the future — `.value` returns null
      // while the provider is still loading (cold start), which surfaced
      // as "No academic year configured."
      final ayId =
          section.academicYearId ??
          (await ref.read(currentAcademicYearProvider.future))?.id;
      if (ayId == null) {
        throw ApiException('No academic year configured.');
      }
      final records = [
        for (final r in _rows)
          AttendanceRecordRow(
            studentId: r.student.id,
            status: r.status,
            remarks: r.remarksController.text.trim(),
          ),
      ];
      if (_sessionId == null) {
        await repo.createSession(
          sectionId: section.id,
          date: _date,
          academicYearId: ayId,
          courseSubjectId: subject?.courseSubjectId,
          records: records,
          status: 'submitted',
        );
      } else {
        await repo.updateSession(sessionId: _sessionId!, records: records);
      }
      if (!mounted) return;
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(const SnackBar(content: Text('Attendance saved.')));
      Navigator.of(context).pop(true);
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _error = e.message;
        _saving = false;
      });
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _error = 'Already saved.';
        _saving = false;
      });
    }
  }

  void _markAll(String status) {
    setState(() {
      _rows = [
        for (final r in _rows)
          _RosterRow(
            student: r.student,
            status: status,
            remarks: r.remarksController.text,
            savedStatus: r.savedStatus,
          ),
      ];
    });
  }

  @override
  void dispose() {
    for (final r in _rows) {
      r.dispose();
    }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final sections = ref.watch(allocatedSectionsProvider);
    return Scaffold(
      appBar: AppBar(title: const Text('Mark attendance')),
      body: sections.when(
        skipLoadingOnReload: true,
        skipLoadingOnRefresh: true,
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (e, _) => ErrorRetryView.fromException(
          ApiException.from(e),
          onRetry: () async => ref.invalidate(allocatedSectionsProvider),
        ),
        data: (list) {
          if (list.isEmpty) {
            return const EmptyView(
              icon: Icons.account_tree_outlined,
              message: 'No sections are allocated to you.',
            );
          }
          return Column(
            children: [
              Padding(
                padding: const EdgeInsets.all(12),
                child: Card(
                  child: Padding(
                    padding: const EdgeInsets.all(12),
                    child: Column(
                      children: [
                        _PickerRow(
                          icon: Icons.account_tree_outlined,
                          label: _section?.fullName ?? 'Section',
                          onTap: () async {
                            final picked = await _pickSection(list);
                            if (picked != null) await _loadSubjects(picked);
                          },
                        ),
                        if (_section != null)
                          _PickerRow(
                            icon: Icons.menu_book_outlined,
                            label: _subject == null
                                ? 'Subject (optional — daily attendance if empty)'
                                : '${_subject!.subjectCode} · ${_subject!.subjectName}',
                            onTap: _pickSubject,
                          ),
                        _PickerRow(
                          icon: Icons.event_outlined,
                          label: Fmt.date(_date),
                          onTap: () async {
                            final picked = await showDatePicker(
                              context: context,
                              initialDate: _date,
                              firstDate: DateTime.now().subtract(
                                const Duration(days: 2),
                              ),
                              lastDate: DateTime.now(),
                            );
                            if (picked != null) {
                              setState(() {
                                _date = picked;
                                _rows = [];
                                _sessionId = null;
                              });
                            }
                          },
                        ),
                        FilledButton.icon(
                          onPressed: _loading ? null : _loadRoster,
                          icon: const Icon(Icons.people_outline),
                          label: Text(
                            _loading
                                ? 'Loading students…'
                                : _rows.isEmpty
                                ? 'Load students'
                                : 'Reload students',
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
              ),
              if (_error != null)
                Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 12),
                  child: InlineError(message: _error!),
                ),
              if (_loading) const LinearProgressIndicator(),
              Expanded(
                child: _rows.isEmpty
                    ? const EmptyView(
                        icon: Icons.people_outline,
                        message:
                            'Pick a section and load students to mark attendance.',
                      )
                    : _RosterList(
                        rows: _rows,
                        onToggle: (row, status) =>
                            setState(() => row.status = status),
                      ),
              ),
              if (_rows.isNotEmpty)
                SafeArea(
                  child: _SaveBar(
                    saving: _saving,
                    onMarkAll: _markAll,
                    onSave: _save,
                  ),
                ),
            ],
          );
        },
      ),
    );
  }

  Future<AllocatedSection?> _pickSection(List<AllocatedSection> list) {
    return showModalBottomSheet<AllocatedSection>(
      context: context,
      showDragHandle: true,
      builder: (context) => SafeArea(
        child: ListView(
          shrinkWrap: true,
          children: [
            for (final s in list)
              ListTile(
                title: Text(s.fullName),
                subtitle: Text('${s.studentCount} students'),
                trailing: s.id == _section?.id ? const Icon(Icons.check) : null,
                onTap: () => Navigator.of(context).pop(s),
              ),
          ],
        ),
      ),
    );
  }

  Future<void> _pickSubject() async {
    final picked = await showModalBottomSheet<FacultyAllocation>(
      context: context,
      showDragHandle: true,
      builder: (context) => SafeArea(
        child: ListView(
          shrinkWrap: true,
          children: [
            ListTile(
              title: const Text('Daily attendance (no subject)'),
              onTap: () => Navigator.of(context).pop(null),
            ),
            for (final s in _subjects)
              ListTile(
                title: Text('${s.subjectCode} · ${s.subjectName}'),
                onTap: () => Navigator.of(context).pop(s),
              ),
          ],
        ),
      ),
    );
    if (picked != null) {
      setState(() {
        _subject = picked;
        _rows = [];
        _sessionId = null;
      });
    }
  }
}

/// Internal roster row with mutable toggle state.
class _RosterRow {
  _RosterRow({
    required this.student,
    required this.status,
    required this.savedStatus,
    String? remarks,
  }) : remarksController = TextEditingController(text: remarks ?? '');

  final RosterStudent student;

  /// Live status being edited.
  String status;

  /// Owns the remark text for this row (kept alive across rebuilds).
  final TextEditingController remarksController;

  /// What the server had saved for this student (null = new session).
  final String? savedStatus;

  void dispose() => remarksController.dispose();
}

/// Section/subject/date picker row.
class _PickerRow extends StatelessWidget {
  const _PickerRow({required this.icon, required this.label, this.onTap});

  final IconData icon;
  final String label;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    return ListTile(
      dense: true,
      contentPadding: EdgeInsets.zero,
      leading: Icon(icon),
      title: Text(label),
      trailing: onTap == null ? null : const Icon(Icons.expand_more),
      onTap: onTap,
    );
  }
}

/// Roster with per-student status segmented control + optional remark.
class _RosterList extends StatelessWidget {
  const _RosterList({required this.rows, required this.onToggle});

  final List<_RosterRow> rows;
  final void Function(_RosterRow, String) onToggle;

  @override
  Widget build(BuildContext context) {
    return ListView.builder(
      padding: const EdgeInsets.fromLTRB(12, 4, 12, 12),
      itemCount: rows.length,
      itemBuilder: (context, i) {
        final row = rows[i];
        return Card(
          margin: const EdgeInsets.only(bottom: 8),
          child: Padding(
            padding: const EdgeInsets.fromLTRB(12, 8, 12, 4),
            child: Column(
              children: [
                Row(
                  children: [
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            row.student.name.isEmpty
                                ? row.student.studentId
                                : row.student.name,
                            style: Theme.of(context).textTheme.titleSmall
                                ?.copyWith(fontWeight: FontWeight.w600),
                          ),
                          Text(
                            row.student.studentId,
                            style: Theme.of(context).textTheme.bodySmall
                                ?.copyWith(
                                  color: Theme.of(
                                    context,
                                  ).colorScheme.onSurfaceVariant,
                                ),
                          ),
                        ],
                      ),
                    ),
                    if (row.savedStatus != null)
                      Text(
                        'saved',
                        style: Theme.of(context).textTheme.labelSmall?.copyWith(
                          color: Theme.of(context).colorScheme.outline,
                        ),
                      ),
                  ],
                ),
                SegmentedButton<String>(
                  segments: const [
                    ButtonSegment(value: 'present', label: Text('P')),
                    ButtonSegment(value: 'absent', label: Text('A')),
                    ButtonSegment(value: 'late', label: Text('L')),
                    ButtonSegment(value: 'leave', label: Text('Lv')),
                  ],
                  selected: {row.status},
                  onSelectionChanged: (s) => onToggle(row, s.first),
                  showSelectedIcon: false,
                ),
                const SizedBox(height: 8),
                TextField(
                  controller: row.remarksController,
                  decoration: const InputDecoration(
                    labelText: 'Remark (optional)',
                    border: OutlineInputBorder(),
                    isDense: true,
                  ),
                  textInputAction: TextInputAction.done,
                ),
                const SizedBox(height: 4),
              ],
            ),
          ),
        );
      },
    );
  }
}

/// Bottom action bar: mark-all + save.
class _SaveBar extends StatelessWidget {
  const _SaveBar({
    required this.saving,
    required this.onMarkAll,
    required this.onSave,
  });

  final bool saving;
  final void Function(String) onMarkAll;
  final VoidCallback onSave;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.fromLTRB(12, 8, 12, 8),
      decoration: BoxDecoration(
        color: Theme.of(context).colorScheme.surface,
        border: Border(
          top: BorderSide(color: Theme.of(context).colorScheme.outlineVariant),
        ),
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Row(
            children: [
              Expanded(
                child: OutlinedButton.icon(
                  onPressed: saving ? null : () => onMarkAll('present'),
                  icon: const Icon(Icons.done_all),
                  label: const Text('All present'),
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: OutlinedButton.icon(
                  onPressed: saving ? null : () => onMarkAll('absent'),
                  icon: const Icon(Icons.person_off_outlined),
                  label: const Text('All absent'),
                ),
              ),
            ],
          ),
          const SizedBox(height: 8),
          SizedBox(
            width: double.infinity,
            child: FilledButton.icon(
              onPressed: saving ? null : onSave,
              icon: saving
                  ? const SizedBox(
                      width: 16,
                      height: 16,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Icon(Icons.save_outlined),
              label: const Text('Save'),
            ),
          ),
        ],
      ),
    );
  }
}
