import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_exception.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/widgets/common.dart';
import '../../assignments/data/assignment_repository.dart';
import '../data/exam_repository.dart';
import 'marks_entry_screen.dart';

/// Faculty edit marks: choose an exam schedule then enter/update marks
/// (mirrors the web "Edit marks" page).
class FacultyEditMarksScreen extends ConsumerStatefulWidget {
  const FacultyEditMarksScreen({super.key});

  @override
  ConsumerState<FacultyEditMarksScreen> createState() =>
      _FacultyEditMarksScreenState();
}

class _FacultyEditMarksScreenState extends ConsumerState<FacultyEditMarksScreen> {
  String _query = '';

  @override
  Widget build(BuildContext context) {
    final schedules = ref.watch(examSchedulesProvider);
    return Scaffold(
      appBar: AppBar(
        title: const Text('Edit marks'),
        actions: [
          IconButton(
            icon: const Icon(Icons.refresh),
            onPressed: () => ref.invalidate(examSchedulesProvider),
          ),
        ],
      ),
      body: schedules.when(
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
          final q = _query.toLowerCase();
          final list = all.where((s) {
            if (q.isEmpty) return true;
            return '${s.subjectName} ${s.subjectCode} ${s.sectionName}'
                .toLowerCase()
                .contains(q);
          }).toList();
          if (all.isEmpty) {
            return ListView(
              children: const [
                SizedBox(height: 120),
                EmptyView(
                  icon: Icons.edit_note_outlined,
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
                        leading: const Icon(Icons.edit_note_outlined),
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