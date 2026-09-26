import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_exception.dart';
import '../../../core/widgets/common.dart';
import '../data/exam_repository.dart';

/// Faculty "View marks" — read-only marks table per exam schedule
/// (`/examination/marks-entries/`), mirroring the web's `/exams/view-marks/`.
class FacultyViewMarksScreen extends ConsumerStatefulWidget {
  const FacultyViewMarksScreen({super.key});

  @override
  ConsumerState<FacultyViewMarksScreen> createState() =>
      _FacultyViewMarksScreenState();
}

class _FacultyViewMarksScreenState
    extends ConsumerState<FacultyViewMarksScreen> {
  int? _scheduleId;
  String _status = '';
  String _query = '';
  List<MarksEntryItem> _rows = const [];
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
      final rows = await ref
          .read(examRepositoryProvider)
          .marks(examScheduleId: _scheduleId);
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

  String _marksText(MarksEntryItem m) {
    if (m.isAbsent) return 'AB';
    final v = m.marks;
    if (v == null) return '—';
    return v == v.roundToDouble() ? v.toStringAsFixed(0) : '$v';
  }

  @override
  Widget build(BuildContext context) {
    final schedules = ref.watch(examSchedulesProvider);
    final theme = Theme.of(context);

    return Scaffold(
      appBar: AppBar(title: const Text('View marks')),
      body: schedules.when(
        skipLoadingOnReload: true,
        skipLoadingOnRefresh: true,
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (e, _) => ErrorRetryView(
          message: 'Could not load exam schedules.',
          onRetry: () => ref.invalidate(examSchedulesProvider),
        ),
        data: (list) {
          return ListView(
            padding: const EdgeInsets.all(12),
            children: [
              FilterBar(
                children: [
                  DropdownButtonFormField<int>(
                    initialValue: _scheduleId,
                    isExpanded: true,
                    decoration: const InputDecoration(
                      labelText: 'Exam — all exams when empty',
                      border: OutlineInputBorder(),
                    ),
                    items: [
                      const DropdownMenuItem(
                        value: null,
                        child: Text('All exams'),
                      ),
                      for (final s in list)
                        DropdownMenuItem(
                          value: s.id,
                          child: Text(
                            [
                              s.examTypeName,
                              s.subjectCode,
                              s.sectionName,
                              s.date,
                            ].join(' · '),
                            overflow: TextOverflow.ellipsis,
                          ),
                        ),
                    ],
                    onChanged: (v) {
                      _scheduleId = v;
                      _load();
                    },
                  ),
                ],
              ),
              const SizedBox(height: 8),
              Row(
                children: [
                  Expanded(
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
                  const SizedBox(width: 8),
                  IconButton(
                    tooltip: 'Reset filters',
                    icon: const Icon(Icons.filter_alt_off_outlined),
                    onPressed: () {
                      setState(() {
                        _scheduleId = null;
                        _status = '';
                        _query = '';
                      });
                      _load();
                    },
                  ),
                ],
              ),
              const SizedBox(height: 8),
              Row(
                children: [
                  for (final (i, s) in const [
                    '',
                    'entered',
                    'approved',
                    'verified',
                    'rejected',
                  ].indexed) ...[
                    if (i > 0) const SizedBox(width: 6),
                    Expanded(
                      child: ChoiceChip(
                        label: Text(
                          s.isEmpty ? 'All' : s,
                          style: const TextStyle(
                            fontSize: 11,
                            fontWeight: FontWeight.w600,
                          ),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                        ),
                        selected: _status == s,
                        onSelected: (_) => setState(() => _status = s),
                        visualDensity: VisualDensity.compact,
                        padding: const EdgeInsets.symmetric(horizontal: 4),
                      ),
                    ),
                  ],
                ],
              ),
              SectionHeader(title: 'Entries'),
              if (_loading)
                const InlineSkeleton(height: 120)
              else if (_error != null)
                ErrorRetryView(message: _error, onRetry: _load)
              else if (_rows.isEmpty)
                const InlineEmpty(
                  icon: Icons.receipt_long_outlined,
                  message: 'No marks entries for this selection yet.',
                )
              else
                _buildEntryList(
                  theme: theme,
                  rows: _rows
                      .where(
                        (m) =>
                            (_status.isEmpty || m.status == _status) &&
                            (_query.isEmpty ||
                                m.studentName.toLowerCase().contains(
                                      _query.toLowerCase(),
                                    ) ||
                                m.rollNumber.toLowerCase().contains(
                                      _query.toLowerCase(),
                                    )),
                      )
                      .toList(),
                ),
            ],
          );
        },
      ),
    );
  }

  Widget _buildEntryList({
    required ThemeData theme,
    required List<MarksEntryItem> rows,
  }) {
    if (rows.isEmpty) {
      return const InlineEmpty(
        icon: Icons.receipt_long_outlined,
        message: 'No marks entries match this filter.',
      );
    }
    return Card(
      margin: EdgeInsets.zero,
      child: Column(
        children: [
          for (final (i, m) in rows.indexed) ...[
            if (i > 0) const Divider(height: 1),
            ListTile(
              title: Text(m.studentName),
              subtitle: Text(
                [
                  if (m.rollNumber.isNotEmpty) m.rollNumber,
                  if (_scheduleId == null && m.subjectCode.isNotEmpty)
                    m.subjectCode,
                ].join(' · '),
              ),
              trailing: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(
                    _marksText(m),
                    style: theme.textTheme.titleSmall,
                  ),
                  const SizedBox(width: 8),
                  StatusChip(status: m.status),
                ],
              ),
            ),
          ],
        ],
      ),
    );
  }
}
