import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_exception.dart';
import '../../../core/widgets/common.dart';
import '../../../core/utils/formatters.dart';
import '../../academic/data/academic_repository.dart';
import '../data/attendance_repository.dart';
import 'scope_filters.dart';

/// Faculty "Attendance summary" — students over a date range
/// (`/attendance/all-students-summary/`), with a subject-wise drill-down
/// per student (`/attendance/student-summary/`).
class AttendanceSummaryScreen extends ConsumerStatefulWidget {
  const AttendanceSummaryScreen({super.key});

  @override
  ConsumerState<AttendanceSummaryScreen> createState() =>
      _AttendanceSummaryScreenState();
}

class _AttendanceSummaryScreenState
    extends ConsumerState<AttendanceSummaryScreen> {
  int? _sectionId;
  int? _programId;
  int? _academicYearId;
  DateTime _from = DateTime(DateTime.now().year, DateTime.now().month, 1);
  DateTime _to = DateTime.now();
  List<StudentSummaryRow> _rows = const [];
  String _query = '';
  bool _loading = true;
  String? _error;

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
      // Same year-scoping as the daily summary: pass the chosen section's
      // own academic year so non-current-year sections aren't missed.
      final sections = await ref.read(allocatedSectionsProvider.future);
      AllocatedSection? chosen;
      for (final s in sections) {
        if (s.id == _sectionId) chosen = s;
      }
      final ayId = _academicYearId ??
          (chosen ?? (sections.isEmpty ? null : sections.first))
              ?.academicYearId;
      final rows = await ref
          .read(attendanceRepositoryProvider)
          .allStudentsSummary(
            sectionId: _sectionId,
            programId: _programId,
            from: _from,
            to: _to,
            academicYearId: ayId,
          );
      if (!mounted) return;
      setState(() {
        _rows = rows;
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

  void _setYear(int? id) {
    _academicYearId = id;
    _programId = null;
    _sectionId = null;
    _load();
  }

  void _setProgram(int? id) {
    _programId = id;
    _sectionId = null;
    _load();
  }

  void _setSection(int? id) {
    _sectionId = id;
    _load();
  }

  Future<void> _pickDate({required bool isFrom}) async {
    final picked = await showDatePicker(
      context: context,
      initialDate: isFrom ? _from : _to,
      firstDate: DateTime(2020),
      lastDate: DateTime.now(),
    );
    if (picked == null) return;
    setState(() => isFrom ? _from = picked : _to = picked);
    _load();
  }

  void _openStudent(StudentSummaryRow row) {
    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (sheetContext) => DraggableScrollableSheet(
        expand: false,
        initialChildSize: 0.65,
        maxChildSize: 0.9,
        builder: (context, scrollController) => _StudentSummarySheet(
          row: row,
          from: _from,
          to: _to,
          controller: scrollController,
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Attendance summary')),
      body: RefreshIndicator(
        onRefresh: () => _load(),
        child: ListView(
          padding: const EdgeInsets.all(12),
          children: [
            ScopeFilters(
              academicYearId: _academicYearId,
              programId: _programId,
              sectionId: _sectionId,
              onAcademicYearChanged: _setYear,
              onProgramChanged: _setProgram,
              onSectionChanged: _setSection,
              label: 'Period & scope',
              extraChildren: [
                FilterField(
                  label: 'From',
                  text: Fmt.dateFull(_from),
                  onTap: () => _pickDate(isFrom: true),
                ),
                FilterField(
                  label: 'To',
                  text: Fmt.dateFull(_to),
                  onTap: () => _pickDate(isFrom: false),
                ),
              ],
            ),
            Padding(
              padding: const EdgeInsets.fromLTRB(12, 4, 12, 4),
              child: TextField(
                decoration: const InputDecoration(
                  isDense: true,
                  hintText: 'Search students...',
                  prefixIcon: Icon(Icons.search, size: 20),
                  border: OutlineInputBorder(),
                ),
                onChanged: (v) => setState(() => _query = v),
              ),
            ),
            if (_loading)
              const InlineSkeleton(height: 180)
            else if (_error != null)
              ErrorRetryView(message: _error, onRetry: _load)
            else
              _SummaryList(
                rows: _query.isEmpty
                    ? _rows
                    : _rows
                          .where(
                            (r) =>
                                r.name.toLowerCase().contains(
                                  _query.toLowerCase(),
                                ) ||
                                r.studentId.toLowerCase().contains(
                                  _query.toLowerCase(),
                                ),
                          )
                          .toList(),
                from: _from,
                to: _to,
                onTap: _openStudent,
              ),
          ],
        ),
      ),
    );
  }
}

/// The roster card + section header shared by loading/error/list states.
class _SummaryList extends StatelessWidget {
  const _SummaryList({
    required this.rows,
    required this.from,
    required this.to,
    required this.onTap,
  });

  final List<StudentSummaryRow> rows;
  final DateTime from;
  final DateTime to;
  final ValueChanged<StudentSummaryRow> onTap;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        SectionHeader(
          title:
              '${rows.length} students · ${Fmt.dateFull(from)} – ${Fmt.dateFull(to)}',
        ),
        if (rows.isEmpty)
          const InlineEmpty(
            icon: Icons.people_outline,
            message: 'No students found for this period.',
          )
        else
          Card(
            margin: EdgeInsets.zero,
            child: Column(
              children: [
                for (final (i, r) in rows.indexed) ...[
                  if (i > 0) const Divider(height: 1),
                  ListTile(
                    title: Text(r.name),
                    subtitle: Text(
                      [
                        if (r.studentId.isNotEmpty) r.studentId,
                        if (r.sectionName.isNotEmpty) r.sectionName,
                        if (r.yearName.isNotEmpty) r.yearName,
                      ].join(' · '),
                    ),
                    trailing: const Icon(Icons.chevron_right),
                    onTap: () => onTap(r),
                  ),
                ],
              ],
            ),
          ),
      ],
    );
  }
}

/// Subject-wise breakdown for one student over the selected period.
class _StudentSummarySheet extends ConsumerStatefulWidget {
  const _StudentSummarySheet({
    required this.row,
    required this.from,
    required this.to,
    required this.controller,
  });

  final StudentSummaryRow row;
  final DateTime from;
  final DateTime to;
  final ScrollController controller;

  @override
  ConsumerState<_StudentSummarySheet> createState() =>
      _StudentSummarySheetState();
}

class _StudentSummarySheetState extends ConsumerState<_StudentSummarySheet> {
  late Future<StudentAttendanceSummary?> _future;

  @override
  void initState() {
    super.initState();
    _future = ref
        .read(attendanceRepositoryProvider)
        .studentSummary(
          studentId: widget.row.studentPk,
          from: widget.from,
          to: widget.to,
        );
  }

  void _retry() {
    setState(() {
      _future = ref
          .read(attendanceRepositoryProvider)
          .studentSummary(
            studentId: widget.row.studentPk,
            from: widget.from,
            to: widget.to,
          );
    });
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return FutureBuilder(
      future: _future,
      builder: (context, snapshot) {
        if (snapshot.connectionState != ConnectionState.done) {
          return const Center(child: CircularProgressIndicator());
        }
        if (snapshot.hasError) {
          return ErrorRetryView(
            message: "Could not load ${widget.row.name}'s summary.",
            onRetry: _retry,
          );
        }
        final summary = snapshot.data;
        if (summary == null) {
          return const InlineEmpty(
            icon: Icons.query_stats,
            message: 'No attendance data.',
          );
        }
        return ListView(
          controller: widget.controller,
          padding: const EdgeInsets.fromLTRB(16, 0, 16, 24),
          children: [
            Text(
              widget.row.name,
              style: theme.textTheme.titleMedium,
              textAlign: TextAlign.center,
            ),
            const SizedBox(height: 12),
            Center(child: PercentRing(percent: summary.overallPercentage)),
            const SizedBox(height: 16),
            for (final s in summary.subjects)
              AttendanceBar(
                label: s.code.isEmpty ? s.name : '${s.code} · ${s.name}',
                present: s.presentCount,
                total: s.totalClasses,
              ),
          ],
        );
      },
    );
  }
}
