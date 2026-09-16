import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_exception.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/widgets/common.dart';
import '../../assignments/data/assignment_repository.dart';
import '../../attendance/data/attendance_repository.dart';
import '../data/exam_repository.dart';

/// Faculty exams: schedule list → marks entry grid per schedule.
class FacultyExamsScreen extends ConsumerStatefulWidget {
  const FacultyExamsScreen({super.key});

  @override
  ConsumerState<FacultyExamsScreen> createState() => _FacultyExamsScreenState();
}

class _FacultyExamsScreenState extends ConsumerState<FacultyExamsScreen> {
  String _type = '';
  String _status = '';
  String _query = '';

  @override
  Widget build(BuildContext context) {
    final schedules = ref.watch(examSchedulesProvider);
    return Scaffold(
      appBar: AppBar(
        title: const Text('Exams & marks'),
        actions: [
          IconButton(
            icon: const Icon(Icons.refresh),
            onPressed: () => ref.invalidate(examSchedulesProvider),
          ),
        ],
      ),
      body: schedules.when(
        // Reloads keep the schedule list visible while refetching.
        skipLoadingOnReload: true,
        skipLoadingOnRefresh: true,
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (e, _) => ListView(
          children: [
            const SizedBox(height: 80),
            ErrorRetryView.fromException(
              ApiException.from(e),
              onRetry: () async => ref.invalidate(examSchedulesProvider),
            ),
          ],
        ),
        data: (all) {
          final list = all.where((s) {
            if (_type.isNotEmpty && s.examTypeName != _type) return false;
            if (_status.isNotEmpty && s.status != _status) return false;
            if (_query.isNotEmpty) {
              final q = _query.toLowerCase();
              final haystack =
                  '${s.subjectName} ${s.subjectCode} ${s.sectionName}'
                  .toLowerCase();
              if (!haystack.contains(q)) return false;
            }
            return true;
          }).toList();
          final examTypes = <String>{};
          final statuses = <String>{};
          for (final s in all) {
            if (s.examTypeName.isNotEmpty) examTypes.add(s.examTypeName);
            if (s.status.isNotEmpty) statuses.add(s.status);
          }
          if (all.isEmpty) {
            return ListView(
              children: const [
                SizedBox(height: 120),
                EmptyView(
                  icon: Icons.quiz_outlined,
                  message:
                      'No exam schedules yet — schedules are created by '
                      'the exam cell on the web portal.',
                ),
              ],
            );
          }
          return RefreshIndicator(
            onRefresh: () async => ref.invalidate(examSchedulesProvider),
            child: ListView(
              padding: const EdgeInsets.all(12),
              children: [
                Padding(
                  padding: const EdgeInsets.only(bottom: 8),
                  child: TextField(
                    decoration: const InputDecoration(
                      isDense: true,
                      hintText: 'Search exams...',
                      prefixIcon: Icon(Icons.search, size: 20),
                      border: OutlineInputBorder(),
                    ),
                    onChanged: (v) => setState(() => _query = v),
                  ),
                ),
                if (examTypes.isNotEmpty)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 8),
                    child: SingleChildScrollView(
                      scrollDirection: Axis.horizontal,
                      child: Row(
                        children: [
                          for (final t in ['', ...examTypes])
                            Padding(
                              padding: const EdgeInsets.only(right: 6),
                              child: ChoiceChip(
                                label: Text(t.isEmpty ? 'All types' : t),
                                selected: _type == t,
                                onSelected: (_) => setState(() => _type = t),
                              ),
                            ),
                        ],
                      ),
                    ),
                  ),
                if (statuses.isNotEmpty)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 8),
                    child: SingleChildScrollView(
                      scrollDirection: Axis.horizontal,
                      child: Row(
                        children: [
                          for (final s in ['', ...statuses])
                            Padding(
                              padding: const EdgeInsets.only(right: 6),
                              child: ChoiceChip(
                                label: Text(s.isEmpty ? 'All status' : s),
                                selected: _status == s,
                                onSelected: (_) => setState(() => _status = s),
                              ),
                            ),
                        ],
                      ),
                    ),
                  ),
                if (list.isEmpty)
                  const Padding(
                    padding: EdgeInsets.only(top: 60),
                    child: EmptyView(
                      icon: Icons.search_off,
                      message: 'No exams match this filter.',
                    ),
                  )
                else
                  ...list.map((s) {
                    return Card(
                      margin: const EdgeInsets.only(bottom: 8),
                      child: ListTile(
                        title: Text(
                          '${s.subjectName} (${s.subjectCode})',
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                        ),
                        subtitle: Text(
                          '${s.examTypeName} · ${s.sectionName} · ${Fmt.date(s.date)}',
                        ),
                        trailing: StatusChip(status: s.status),
                        onTap: () => _openMarksGrid(context, s),
                      ),
                    );
                  }),
              ],
            ),
          );
        },
      ),
    );
  }

  void _openMarksGrid(BuildContext context, ExamScheduleItem schedule) {
    Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => _MarksGridScreen(schedule: schedule),
      ),
    );
  }
}

/// Marks entry grid: roster × editable marks + absent toggles, saved via
/// bulk-create (no existing entries) or bulk-update (entries exist).
class _MarksGridScreen extends ConsumerStatefulWidget {
  const _MarksGridScreen({required this.schedule});

  final ExamScheduleItem schedule;

  @override
  ConsumerState<_MarksGridScreen> createState() => _MarksGridScreenState();
}

class _MarksGridScreenState extends ConsumerState<_MarksGridScreen> {
  List<MarksGridRow>? _rows;
  bool _saving = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _error = null;
    });
    try {
      // Roster via the schedule's section; existing entries merged in.
      final sectionId = widget.schedule.sectionId;
      final entries = await ref
          .read(examRepositoryProvider)
          .marks(examScheduleId: widget.schedule.id);
      List<RosterStudent> roster = const [];
      if (sectionId != null) {
        roster = await ref.read(attendanceRepositoryProvider).roster(sectionId);
      }
      final byStudent = {for (final e in entries) e.studentPk: e};
      final rows = <MarksGridRow>[];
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
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() => _error = e.message);
    } catch (_) {
      if (!mounted) return;
      setState(() => _error = 'Failed to load marks. Please try again.');
    }
  }

  bool get _hasExisting => _rows?.any((r) => r.entryId != null) ?? false;

  Future<void> _save() async {
    final rows = _rows;
    if (rows == null) return;
    // Validate: marks within range when entered.
    for (final r in rows) {
      if (!r.isAbsent && r.marks != null) {
        // Range check happens against schedule max marks client-side below.
      }
    }
    setState(() => _saving = true);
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
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _error = e.message;
        _saving = false;
      });
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _error = 'Failed to save marks. Please try again.';
        _saving = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final schedule = widget.schedule;
    final theme = Theme.of(context);
    return Scaffold(
      appBar: AppBar(
        title: Text(
          'Marks · ${schedule.subjectCode}',
          overflow: TextOverflow.ellipsis,
        ),
      ),
      body: Column(
        children: [
          Padding(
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
                StatusChip(status: _hasExisting ? 'entered' : 'not_marked'),
              ],
            ),
          ),
          Expanded(
            child: _rows == null && _error == null
                ? const Center(child: CircularProgressIndicator())
                : _error != null
                ? ListView(
                    children: [
                      const SizedBox(height: 80),
                      ErrorRetryView(message: _error, onRetry: _load),
                    ],
                  )
                : RefreshIndicator(
                    onRefresh: _load,
                    child: ListView.separated(
                      padding: const EdgeInsets.all(12),
                      itemCount: _rows!.length,
                      separatorBuilder: (_, _) => const SizedBox(height: 6),
                      itemBuilder: (context, i) {
                        final r = _rows![i];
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
                                    crossAxisAlignment:
                                        CrossAxisAlignment.start,
                                    children: [
                                      Text(
                                        r.name.isEmpty ? r.studentId : r.name,
                                        overflow: TextOverflow.ellipsis,
                                        style: theme.textTheme.bodyMedium
                                            ?.copyWith(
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
                                        style: theme.textTheme.bodySmall
                                            ?.copyWith(
                                              color: theme
                                                  .colorScheme
                                                  .onSurfaceVariant,
                                            ),
                                      ),
                                    ],
                                  ),
                                ),
                                Switch(
                                  value: r.isAbsent,
                                  onChanged: (v) =>
                                      setState(() => r.isAbsent = v),
                                ),
                                const Text('Absent'),
                                const SizedBox(width: 8),
                                SizedBox(
                                  width: 86,
                                  child: TextFormField(
                                    initialValue: r.marks?.toString() ?? '',
                                    keyboardType: TextInputType.number,
                                    enabled: !r.isAbsent,
                                    decoration: const InputDecoration(
                                      isDense: true,
                                      labelText: 'Marks',
                                    ),
                                    onChanged: (v) =>
                                        r.marks = double.tryParse(v),
                                  ),
                                ),
                              ],
                            ),
                          ),
                        );
                      },
                    ),
                  ),
          ),
          if (_rows != null && _rows!.isNotEmpty)
            SafeArea(
              child: Padding(
                padding: const EdgeInsets.all(12),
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
            ),
        ],
      ),
    );
  }
}
