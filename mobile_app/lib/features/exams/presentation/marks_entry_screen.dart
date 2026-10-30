import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_exception.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/widgets/common.dart';
import '../../academic/data/academic_repository.dart';
import '../../assignments/data/assignment_repository.dart';
import '../../attendance/data/attendance_repository.dart';
import '../data/exam_repository.dart';

/// Marks entry grid: roster × editable marks + absent toggles, saved via
/// bulk-create (no existing entries) or bulk-update (entries exist).
class MarksEntryScreen extends ConsumerStatefulWidget {
  const MarksEntryScreen({super.key, required this.schedule});

  final ExamScheduleItem schedule;

  @override
  ConsumerState<MarksEntryScreen> createState() => _MarksEntryScreenState();
}

class _MarksEntryScreenState extends ConsumerState<MarksEntryScreen> {
  List<MarksGridRow>? _rows;
  bool _saving = false;
  String? _error;

  /// Schedule-wide maximum marks (from existing entries — uniform per
  /// exam type) used to block saves that would trip the server's
  /// "exceeds maximum marks" validation.
  double? _maxMarks;

  /// Save-request failures. Kept separate from [_error] so a rejected save
  /// never hides the roster: the user must see which rows are incomplete.
  String? _saveError;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _error = null;
      _saveError = null;
    });
    try {
      // Roster via the schedule's section; existing entries merged in. An
      // elective exam (e.g. a language) must only list students registered
      // for that subject — resolve the elective's course-subject from the
      // faculty's own allocations (section + subject code) and pass it so
      // the server narrows the roster (mirrors `marks_entry.js`).
      final sectionId = widget.schedule.sectionId;
      final entries = await ref
          .read(examRepositoryProvider)
          .marks(examScheduleId: widget.schedule.id);
      List<RosterStudent> roster = const [];
      if (sectionId != null) {
        int? electiveSubjectId;
        try {
          final allocations = await ref.read(myAllocationsProvider.future);
          for (final a in allocations) {
            if (a.isElective &&
                a.sectionId == sectionId &&
                a.subjectCode == widget.schedule.subjectCode) {
              electiveSubjectId = a.courseSubjectId;
              break;
            }
          }
        } catch (_) {
          // Offline or allocation fetch failed — fall back to the whole
          // section rather than blocking the marks grid.
        }
        roster = await ref
            .read(attendanceRepositoryProvider)
            .roster(sectionId, electiveSubjectId: electiveSubjectId);
      }
      final byStudent = {for (final e in entries) e.studentPk: e};
      final rows = <MarksGridRow>[];
      // Max marks are uniform across the schedule's exam type. Entries carry
      // it; for a fresh schedule resolve it from exam-types instead so the
      // over-max guard works before any entry exists (keeps the request off
      // the server even if the backend is an older version that returns
      // Django's raw HTML 500 for over-max saves).
      _maxMarks = entries.isNotEmpty ? entries.first.maxMarks : null;
      if (_maxMarks == null && widget.schedule.examTypeId != null) {
        try {
          final types = await ref.read(examTypesProvider.future);
          for (final t in types) {
            if (t.id == widget.schedule.examTypeId) {
              _maxMarks = t.maxMarks;
              break;
            }
          }
        } catch (_) {
          // Offline or endpoint failure — leave the max unknown rather than
          // block the page; the server's own checks still apply.
        }
      }
      // Existing entries first (covers students no longer on the roster).
      for (final e in entries) {
        rows.add(
          MarksGridRow(
            studentPk: e.studentPk,
            studentId: e.studentId,
            rollNumber: e.rollNumber,
            name: e.studentName,
            entryId: e.id,
            marks: e.marks,
            isAbsent: e.isAbsent,
            remarks: e.remarks,
            status: e.status,
          ),
        );
      }
      for (final s in roster) {
        if (byStudent.containsKey(s.id)) continue;
        rows.add(
          MarksGridRow(
            studentPk: s.id,
            studentId: s.studentId,
            rollNumber: s.rollNumber ?? '',
            name: s.name,
          ),
        );
      }
      if (!mounted) return;
      setState(() => _rows = rows);
    } catch (e) {
      if (!mounted) return;
      setState(() => _error = ApiException.from(e).message);
    }
  }

  bool get _hasExisting => _rows?.any((r) => r.entryId != null) ?? false;

  Future<void> _save() async {
    final rows = _rows;
    if (rows == null) return;
    final maxMarks = _maxMarks;
    if (maxMarks != null) {
      final overMax = rows
          .where((r) => !r.isAbsent && r.marks != null && r.marks! > maxMarks)
          .length;
      if (overMax > 0) {
        setState(() {
          _saveError = 'Marks exceed the maximum ($maxMarks) for this exam. '
              'Adjust the values or mark students absent.';
        });
        return;
      }
    }
    setState(() {
      _saving = true;
      _saveError = null;
    });
    try {
      await ref
          .read(examRepositoryProvider)
          .saveMarks(
            examScheduleId: widget.schedule.id,
            rows: rows,
            update: _hasExisting,
          );
      if (!mounted) return;
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(const SnackBar(content: Text('Marks saved.')));
      setState(() => _saving = false);
      await _load();
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _saveError = ApiException.from(e).message;
        _saving = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final schedule = widget.schedule;
    final theme = Theme.of(context);
    final cs = theme.colorScheme;
    final rows = _rows;
    return Scaffold(
      appBar: AppBar(
        title: Text(
          'Marks · ${schedule.subjectCode}',
          overflow: TextOverflow.ellipsis,
        ),
      ),
      body: RefreshIndicator(
        onRefresh: _load,
        child: CustomScrollView(
          // Always draggable so long rosters scroll and pull-to-refresh
          // works even when the visible content is short.
          physics: const AlwaysScrollableScrollPhysics(),
          slivers: [
            SliverToBoxAdapter(
              child: Padding(
                padding: const EdgeInsets.fromLTRB(16, 10, 16, 0),
                child: Row(
                  children: [
                    Expanded(
                      child: Text(
                        '${schedule.examTypeName} · ${schedule.sectionName} · ${Fmt.date(schedule.date)}',
                        style: theme.textTheme.bodySmall?.copyWith(
                          color: theme.colorScheme.onSurfaceVariant,
                        ),
                      ),
                    ),
                    if (_maxMarks != null) ...[
                      const SizedBox(width: 8),
                      Chip(
                        label: Text(
                          _maxMarks!.roundToDouble() == _maxMarks
                              ? 'Max ${_maxMarks!.toStringAsFixed(0)}'
                              : 'Max $_maxMarks',
                          style: theme.textTheme.labelSmall,
                        ),
                        visualDensity: VisualDensity.compact,
                        materialTapTargetSize:
                            MaterialTapTargetSize.shrinkWrap,
                        padding: const EdgeInsets.symmetric(horizontal: 4),
                      ),
                    ],
                    const SizedBox(width: 8),
                    StatusChip(status: _hasExisting ? 'entered' : 'not_marked'),
                  ],
                ),
              ),
            ),
            if (_saveError != null)
              SliverToBoxAdapter(
                child: Card(
                  color: cs.errorContainer,
                  margin: const EdgeInsets.fromLTRB(12, 8, 12, 0),
                  child: Padding(
                    padding: const EdgeInsets.fromLTRB(12, 6, 4, 6),
                    child: Row(
                      children: [
                        Icon(Icons.error_outline, size: 20, color: cs.error),
                        const SizedBox(width: 10),
                        Expanded(
                          child: Text(
                            _saveError!,
                            style: TextStyle(color: cs.onErrorContainer),
                          ),
                        ),
                        IconButton(
                          icon: const Icon(Icons.close, size: 18),
                          color: cs.onErrorContainer,
                          onPressed: () => setState(() => _saveError = null),
                        ),
                      ],
                    ),
                  ),
                ),
              ),
            if (_error != null)
              SliverFillRemaining(
                hasScrollBody: false,
                child: Padding(
                  padding: const EdgeInsets.all(12),
                  child: ErrorRetryView(message: _error, onRetry: _load),
                ),
              )
            else if (rows == null)
              const SliverFillRemaining(
                hasScrollBody: false,
                child: Center(child: CircularProgressIndicator()),
              )
            else if (rows.isEmpty)
              const SliverFillRemaining(
                hasScrollBody: false,
                child: Center(
                  child: EmptyView(
                    icon: Icons.people_outline,
                    message: 'No students to mark for this schedule.',
                  ),
                ),
              )
            else
              SliverPadding(
                padding: const EdgeInsets.all(12),
                sliver: SliverList.separated(
                  itemCount: rows.length,
                  separatorBuilder: (_, _) => const SizedBox(height: 6),
                  itemBuilder: (context, i) {
                    final r = rows[i];
                    final needsMarks = !r.isAbsent && r.marks == null;
                    final maxMarks = _maxMarks;
                    final overMax = !r.isAbsent &&
                        maxMarks != null &&
                        r.marks != null &&
                        r.marks! > maxMarks;
                    return Card(
                      margin: EdgeInsets.zero,
                      child: Padding(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 12,
                          vertical: 6,
                        ),
                        child: Row(
                          children: [
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text(
                                    r.name.isEmpty ? r.studentId : r.name,
                                    overflow: TextOverflow.ellipsis,
                                    style: theme.textTheme.bodyMedium?.copyWith(
                                      fontWeight: FontWeight.w600,
                                      decoration: r.isAbsent
                                          ? TextDecoration.lineThrough
                                          : null,
                                    ),
                                  ),
                                  Text(
                                    [
                                          r.studentId,
                                          r.rollNumber,
                                          if (r.entryId != null) r.status,
                                        ]
                                        .where((s) => s.isNotEmpty)
                                        .join(' · '),
                                    style: theme.textTheme.bodySmall?.copyWith(
                                      color:
                                          theme.colorScheme.onSurfaceVariant,
                                    ),
                                  ),
                                ],
                              ),
                            ),
                            Switch(
                              value: r.isAbsent,
                              onChanged: (v) => setState(() => r.isAbsent = v),
                            ),
                            const Text('Absent'),
                            const SizedBox(width: 8),
                            SizedBox(
                              width: 86,
                              child: TextFormField(
                                initialValue: r.marks?.toString() ?? '',
                                keyboardType: TextInputType.number,
                                enabled: !r.isAbsent,
                                decoration: InputDecoration(
                                  isDense: true,
                                  labelText: 'Marks',
                                  errorText: needsMarks
                                      ? 'Required'
                                      : overMax
                                          ? 'Max ${maxMarks.toStringAsFixed(0)}'
                                          : null,
                                ),
                                onChanged: (v) => r.marks = double.tryParse(v),
                              ),
                            ),
                          ],
                        ),
                      ),
                    );
                  },
                ),
              ),
          ],
        ),
      ),
      bottomNavigationBar: rows != null && rows.isNotEmpty
          ? SafeArea(
              child: Padding(
                padding: const EdgeInsets.fromLTRB(12, 0, 12, 12),
                child: SizedBox(
                  width: double.infinity,
                  child: FilledButton.icon(
                    onPressed: _saving ? null : _save,
                    icon: _saving
                        ? const SizedBox(
                            width: 16,
                            height: 16,
                            child: CircularProgressIndicator(strokeWidth: 2),
                          )
                        : const Icon(Icons.save_outlined),
                    label: Text(_hasExisting ? 'Update marks' : 'Submit marks'),
                  ),
                ),
              ),
            )
          : null,
    );
  }
}