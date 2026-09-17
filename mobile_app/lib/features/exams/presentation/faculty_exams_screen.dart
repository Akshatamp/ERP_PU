import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_exception.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/widgets/common.dart';
import '../../assignments/data/assignment_repository.dart';
import '../data/exam_repository.dart';
import 'marks_entry_screen.dart';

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
        builder: (_) => MarksEntryScreen(schedule: schedule),
      ),
    );
  }
}