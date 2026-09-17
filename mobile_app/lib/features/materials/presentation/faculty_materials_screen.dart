import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_exception.dart';
import '../../../core/widgets/common.dart';
import '../../academic/data/academic_repository.dart';
import '../data/material_repository.dart';

/// Faculty study materials: my uploads (open + delete) + upload sheet.
class FacultyMaterialsScreen extends ConsumerStatefulWidget {
  const FacultyMaterialsScreen({super.key});

  @override
  ConsumerState<FacultyMaterialsScreen> createState() =>
      _FacultyMaterialsScreenState();
}

class _FacultyMaterialsScreenState
    extends ConsumerState<FacultyMaterialsScreen> {
  String _type = '';
  String _subject = '';
  String _section = '';

  static const _typeLabels = <String, String>{
    '': 'All types',
    'lecture_notes': 'Notes',
    'presentation': 'Slides',
    'question_bank': 'Question bank',
    'other': 'Other',
  };

  Future<void> _open(StudyMaterialItem m) async {
    try {
      await ref.read(materialRepositoryProvider).openMaterial(m);
    } on ApiException {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Could not open this material.')),
      );
    }
  }

  Future<void> _delete(StudyMaterialItem m) async {
    final ok = await confirmAction(
      context,
      title: 'Delete "${m.title}"?',
      message:
          'Students will no longer see this material. '
          'This cannot be undone.',
    );
    if (!ok || !mounted) return;
    try {
      await ref.read(materialRepositoryProvider).delete(m.id);
      ref.invalidate(facultyMaterialsProvider);
      ref.invalidate(studentMaterialsProvider);
      if (!mounted) return;
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(const SnackBar(content: Text('Material deleted.')));
    } on ApiException catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(SnackBar(content: Text(e.message)));
    }
  }

  void _openUploadSheet() {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (_) => const _UploadSheet(),
    );
  }

  @override
  Widget build(BuildContext context) {
    final materials = ref.watch(facultyMaterialsProvider);
    final cs = Theme.of(context).colorScheme;
    return Scaffold(
      appBar: AppBar(
        title: const Text('Study materials'),
        actions: [
          IconButton(
            tooltip: 'Upload material',
            icon: const Icon(Icons.upload_file_outlined),
            onPressed: _openUploadSheet,
          ),
          IconButton(
            icon: const Icon(Icons.refresh),
            onPressed: () => ref.invalidate(facultyMaterialsProvider),
          ),
        ],
      ),
      body: materials.when(
        // After upload/delete the old list stays visible while refetching.
        skipLoadingOnReload: true,
        skipLoadingOnRefresh: true,
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (e, _) => ListView(
          children: [
            const SizedBox(height: 80),
            ErrorRetryView.fromException(
              ApiException.from(e),
              onRetry: () async => ref.invalidate(facultyMaterialsProvider),
            ),
          ],
        ),
        data: (list) {
          final subjects = <String>[];
          final sections = <String>[];
          for (final m in list) {
            final c = m.subjectCode;
            if (c.isNotEmpty && !subjects.contains(c)) subjects.add(c);
            final s = m.sectionName;
            if (s.isNotEmpty && !sections.contains(s)) sections.add(s);
          }
          final filtered = list
              .where(
                (m) =>
                    (_subject.isEmpty || m.subjectCode == _subject) &&
                    (_type.isEmpty || m.type == _type) &&
                    (_section.isEmpty || m.sectionName == _section),
              )
              .toList();
          return Column(
            children: [
              if (list.isNotEmpty)
                Padding(
                  padding: const EdgeInsets.fromLTRB(12, 10, 12, 4),
                  child: FilterBar(
                    children: [
                      if (sections.length > 1)
                        DropdownButtonFormField<String>(
                          initialValue: _section,
                          isExpanded: true,
                          decoration: const InputDecoration(
                            labelText: 'Section',
                            border: OutlineInputBorder(),
                          ),
                          items: [
                            const DropdownMenuItem(
                              value: '',
                              child: Text('All sections'),
                            ),
                            for (final s in sections)
                              DropdownMenuItem(
                                value: s,
                                child: Text(
                                  s,
                                  overflow: TextOverflow.ellipsis,
                                ),
                              ),
                          ],
                          onChanged: (v) => setState(() => _section = v ?? ''),
                        ),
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
                            height: list.isEmpty ||
                                    _subject.isNotEmpty ||
                                    _type.isNotEmpty ||
                                    _section.isNotEmpty
                                ? 60
                                : 120,
                          ),
                          EmptyView(
                            icon: Icons.folder_shared_outlined,
                            message: list.isEmpty
                                ? 'No materials uploaded yet — tap the '
                                      'upload icon.'
                                : 'No materials match this filter.',
                          ),
                        ],
                      )
                    : RefreshIndicator(
                        onRefresh: () async =>
                            ref.invalidate(facultyMaterialsProvider),
                        child: ListView.separated(
                          padding: const EdgeInsets.fromLTRB(12, 4, 12, 12),
                          itemCount: filtered.length,
                          separatorBuilder: (_, _) => const SizedBox(height: 4),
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
                                  '${m.subjectCode} · ${m.sectionName}'
                                  '${m.fileName.isEmpty ? '' : ' · ${m.fileName}'}',
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                ),
                                trailing: Row(
                                  mainAxisSize: MainAxisSize.min,
                                  children: [
                                    IconButton(
                                      tooltip: 'Open',
                                      icon: const Icon(Icons.open_in_new),
                                      onPressed: () => _open(m),
                                    ),
                                    IconButton(
                                      tooltip: 'Delete',
                                      icon: Icon(
                                        Icons.delete_outline,
                                        color: cs.error,
                                      ),
                                      onPressed: () => _delete(m),
                                    ),
                                  ],
                                ),
                                onTap: () => _open(m),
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
}

/// Faculty upload form (multipart with the picked file).
class _UploadSheet extends ConsumerStatefulWidget {
  const _UploadSheet();

  @override
  ConsumerState<_UploadSheet> createState() => _UploadSheetState();
}

class _UploadSheetState extends ConsumerState<_UploadSheet> {
  final _title = TextEditingController();
  final _description = TextEditingController();
  FacultyAllocation? _alloc;
  String _type = 'lecture_notes';
  String? _filePath;
  String? _fileName;
  bool _saving = false;
  String? _error;

  static const _types = {
    'lecture_notes': 'Lecture notes',
    'presentation': 'Presentation',
    'question_bank': 'Question bank',
    'other': 'Other',
  };

  @override
  void dispose() {
    _title.dispose();
    _description.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    final alloc = _alloc;
    if (_title.text.trim().isEmpty) {
      setState(() => _error = 'Title is required.');
      return;
    }
    if (alloc == null) {
      setState(() => _error = 'Pick a subject & section.');
      return;
    }
    if (_filePath == null) {
      setState(() => _error = 'Attach a file to upload.');
      return;
    }
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      await ref
          .read(materialRepositoryProvider)
          .upload(
            title: _title.text.trim(),
            description: _description.text.trim(),
            type: _type,
            courseSubjectId: alloc.courseSubjectId,
            sectionId: alloc.sectionId,
            academicYearId: alloc.academicYearId,
            filePath: _filePath!,
            fileName: _fileName ?? 'material',
          );
      ref.invalidate(facultyMaterialsProvider);
      ref.invalidate(studentMaterialsProvider);
      if (!mounted) return;
      Navigator.of(context).pop();
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(const SnackBar(content: Text('Material uploaded.')));
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _error = e.message;
      });
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final allocationsAsync = ref.watch(myAllocationsProvider);
    return Padding(
      padding: EdgeInsets.only(
        left: 20,
        right: 20,
        bottom: MediaQuery.of(context).viewInsets.bottom + 24,
      ),
      child: ListView(
        shrinkWrap: true,
        children: [
          Text(
            'Upload material',
            style: Theme.of(
              context,
            ).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 14),
          allocationsAsync.when(
            loading: () => const InlineSkeleton(height: 56),
            error: (e, _) =>
                const InlineError(message: 'Could not load your allocations.'),
            data: (allocs) => DropdownButtonFormField<FacultyAllocation>(
              initialValue: _alloc,
              isExpanded: true,
              items: [
                for (final a in allocs)
                  DropdownMenuItem(
                    value: a,
                    child: Text(
                      '${a.subjectCode} · ${a.sectionName} (${a.subjectName})',
                      overflow: TextOverflow.ellipsis,
                    ),
                  ),
              ],
              onChanged: (a) => _alloc = a,
              decoration: const InputDecoration(labelText: 'Subject & section'),
            ),
          ),
          const SizedBox(height: 10),
          DropdownButtonFormField<String>(
            initialValue: _type,
            isExpanded: true,
            items: [
              for (final e in _types.entries)
                DropdownMenuItem(value: e.key, child: Text(e.value)),
            ],
            onChanged: (v) => _type = v ?? 'lecture_notes',
            decoration: const InputDecoration(labelText: 'Material type'),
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
                child: OutlinedButton.icon(
                  onPressed: _pickFile,
                  icon: const Icon(Icons.attach_file),
                  label: Text(_fileName ?? 'Attach file (pdf/doc/ppt)'),
                ),
              ),
              if (_filePath != null)
                IconButton(
                  icon: const Icon(Icons.close),
                  onPressed: _clearFile,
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
                  : const Icon(Icons.upload_file),
              label: const Text('Upload'),
            ),
          ),
        ],
      ),
    );
  }

  Future<void> _pickFile() async {
    final files = await FilePicker.pickFiles(
      type: FileType.custom,
      allowedExtensions: ['pdf', 'doc', 'docx', 'ppt', 'pptx', 'zip'],
    );
    if (files.isEmpty) return;
    final file = files.first;
    if (file.path != null) {
      setState(() {
        _filePath = file.path;
        _fileName = file.name;
      });
    }
  }

  void _clearFile() {
    setState(() {
      _filePath = null;
      _fileName = null;
    });
  }
}
