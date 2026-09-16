import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_exception.dart';
import '../../../core/widgets/common.dart';
import '../data/material_repository.dart';

/// Student study materials with download/open, filterable by subject and
/// material type.
class StudentMaterialsScreen extends ConsumerStatefulWidget {
  const StudentMaterialsScreen({super.key});

  @override
  ConsumerState<StudentMaterialsScreen> createState() =>
      _StudentMaterialsScreenState();
}

class _StudentMaterialsScreenState extends ConsumerState<StudentMaterialsScreen> {
  String _subject = '';
  String _type = '';

  static const _typeLabels = <String, String>{
    '': 'All types',
    'lecture_notes': 'Notes',
    'presentation': 'Slides',
    'question_bank': 'Question bank',
    'other': 'Other',
  };

  @override
  Widget build(BuildContext context) {
    final materials = ref.watch(studentMaterialsProvider);
    return Scaffold(
      appBar: AppBar(title: const Text('Study materials')),
      body: materials.when(
        skipLoadingOnReload: true,
        skipLoadingOnRefresh: true,
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (e, _) => ListView(
          children: [
            const SizedBox(height: 80),
            ErrorRetryView.fromException(
              ApiException.from(e),
              onRetry: () async => ref.invalidate(studentMaterialsProvider),
            ),
          ],
        ),
        data: (list) {
          final subjects = <String>[];
          for (final m in list) {
            final c = m.subjectCode;
            if (c.isNotEmpty && !subjects.contains(c)) subjects.add(c);
          }
          final filtered = list
              .where(
                (m) =>
                    (_subject.isEmpty || m.subjectCode == _subject) &&
                    (_type.isEmpty || m.type == _type),
              )
              .toList();
          return Column(
            children: [
              if (list.isNotEmpty)
                Padding(
                  padding: const EdgeInsets.fromLTRB(12, 10, 12, 4),
                  child: FilterBar(
                    children: [
                      DropdownButtonFormField<String>(
                        initialValue: _subject,
                        isExpanded: true,
                        decoration: const InputDecoration(
                          labelText: 'Subject',
                          border: OutlineInputBorder(),
                        ),
                        items: [
                          const DropdownMenuItem(
                            value: '',
                            child: Text('All subjects'),
                          ),
                          for (final s in subjects)
                            DropdownMenuItem(
                              value: s,
                              child: Text(s, overflow: TextOverflow.ellipsis),
                            ),
                        ],
                        onChanged: (v) => setState(() => _subject = v ?? ''),
                      ),
                      DropdownButtonFormField<String>(
                        initialValue: _type,
                        isExpanded: true,
                        decoration: const InputDecoration(
                          labelText: 'Type',
                          border: OutlineInputBorder(),
                        ),
                        items: [
                          for (final e in _typeLabels.entries)
                            DropdownMenuItem(
                              value: e.key,
                              child: Text(e.value),
                            ),
                        ],
                        onChanged: (v) => setState(() => _type = v ?? ''),
                      ),
                    ],
                  ),
                ),
              Expanded(
                child: filtered.isEmpty
                    ? ListView(
                        children: [
                          SizedBox(
                            height: list.isEmpty || _subject.isNotEmpty ||
                                    _type.isNotEmpty
                                ? 60
                                : 120,
                          ),
                          EmptyView(
                            icon: Icons.folder_shared_outlined,
                            message: list.isEmpty
                                ? 'No materials shared with your sections yet.'
                                : 'No materials match this filter.',
                          ),
                        ],
                      )
                    : RefreshIndicator(
                        onRefresh: () async =>
                            ref.invalidate(studentMaterialsProvider),
                        child: ListView.separated(
                          padding: const EdgeInsets.all(12),
                          itemCount: filtered.length,
                          separatorBuilder: (_, _) => const SizedBox(height: 8),
                          itemBuilder: (context, i) {
                            final m = filtered[i];
                            return Card(
                              margin: EdgeInsets.zero,
                              child: ListTile(
                                leading: const Icon(Icons.description_outlined),
                                title: Text(
                                  m.title,
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                ),
                                subtitle: Text(
                                  '${m.subjectCode} · ${m.facultyName}'
                                  '${m.fileName.isEmpty ? '' : ' · ${m.fileName}'}',
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                ),
                                trailing: IconButton(
                                  icon: const Icon(Icons.open_in_new),
                                  onPressed: () => _open(context, m),
                                ),
                                onTap: () => _open(context, m),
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

  Future<void> _open(BuildContext context, StudyMaterialItem m) async {
    final messenger = ScaffoldMessenger.of(context);
    try {
      await ref.read(materialRepositoryProvider).openMaterial(m);
    } on ApiException catch (e) {
      messenger.showSnackBar(SnackBar(content: Text(e.message)));
    } catch (_) {
      messenger.showSnackBar(
        const SnackBar(content: Text('Could not open this material.')),
      );
    }
  }
}