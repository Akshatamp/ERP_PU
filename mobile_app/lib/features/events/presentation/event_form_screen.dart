import 'dart:io';

import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/config.dart';
import '../../../core/network/api_exception.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/widgets/common.dart';
import '../data/event_repository.dart';

/// Create/edit event form for faculty. Audience targeting hides behind the
/// global switch (global drops all targets server-side anyway). Images are
/// added via the file picker and removed with the × on each tile; existing
/// gallery images are shown as remote thumbnails.
class EventFormScreen extends ConsumerStatefulWidget {
  const EventFormScreen({super.key, this.event});

  /// Null → create; set → edit (delete/publish live in the app bar).
  final EventItem? event;

  @override
  ConsumerState<EventFormScreen> createState() => _EventFormScreenState();
}

class _EventFormScreenState extends ConsumerState<EventFormScreen> {
  late final TextEditingController _title;
  late final TextEditingController _description;
  late final TextEditingController _venue;

  DateTime _start = DateTime.now().add(const Duration(hours: 1));
  DateTime? _end;
  bool _isGlobal = true;

  late final Set<int> _roleIds;
  late final Set<int> _deptIds;
  late final Set<int> _sectionIds;
  final List<String> _newImages = [];
  final Set<int> _removals = {};

  bool _saving = false;

  EventItem? get _event => widget.event;

  @override
  void initState() {
    super.initState();
    final e = _event;
    _title = TextEditingController(text: e?.title ?? '');
    _description = TextEditingController(text: e?.description ?? '');
    _venue = TextEditingController(text: e?.venue ?? '');
    final start = Fmt.tryParse(e?.startAt);
    if (start != null) _start = start;
    _end = Fmt.tryParse(e?.endAt);
    _isGlobal = e?.isGlobal ?? true;
    _roleIds = {...?e?.targetRoles};
    _deptIds = {...?e?.targetDepartments};
    _sectionIds = {...?e?.targetSections};
  }

  @override
  void dispose() {
    _title.dispose();
    _description.dispose();
    _venue.dispose();
    super.dispose();
  }

  Future<DateTime?> _pickDate(DateTime current) => showDatePicker(
    context: context,
    initialDate: current,
    firstDate: DateTime(2020),
    lastDate: DateTime(2035),
  );

  Future<TimeOfDay?> _pickTime(DateTime current) => showTimePicker(
    context: context,
    initialTime: TimeOfDay.fromDateTime(current),
  );

  Future<void> _setStart() async {
    final d = await _pickDate(_start);
    if (d == null) return;
    final t = await _pickTime(_start);
    if (!mounted) return;
    setState(() {
      _start = DateTime(d.year, d.month, d.day, t?.hour ?? _start.hour, t?.minute ?? _start.minute);
      if (_end != null && _end!.isBefore(_start)) {
        _end = _start.add(const Duration(hours: 1));
      }
    });
  }

  Future<void> _setEnd() async {
    final d = await _pickDate(_end ?? _start);
    if (d == null) return;
    final t = await _pickTime(_end ?? _start);
    if (!mounted) return;
    setState(() {
      _end = DateTime(d.year, d.month, d.day, t?.hour ?? _start.hour, t?.minute ?? _start.minute);
    });
  }

  Future<void> _pickImages() async {
    final files = await FilePicker.pickFiles(
      type: FileType.custom,
      allowedExtensions: const ['jpg', 'jpeg', 'png', 'gif', 'webp'],
    );
    if (files.isEmpty) return;
    setState(() {
      for (final f in files) {
        final p = f.path;
        if (p != null) _newImages.add(p);
      }
    });
  }

  Future<void> _save({required bool publishAfter}) async {
    final title = _title.text.trim();
    if (title.isEmpty) {
      _toast('Enter a title for the event.');
      return;
    }
    final noAudience =
        _roleIds.isEmpty && _deptIds.isEmpty && _sectionIds.isEmpty;
    final publishWide = publishAfter && noAudience && !_isGlobal;
    final draft = EventDraft(
      title: title,
      description: _description.text.trim(),
      venue: _venue.text.trim(),
      startAt: _start,
      endAt: _end,
      isGlobal: _isGlobal || publishWide,
      targetRoles: (_isGlobal || publishWide) ? const [] : _roleIds.toList(),
      targetDepartments: (_isGlobal || publishWide)
          ? const []
          : _deptIds.toList(),
      targetSections: (_isGlobal || publishWide)
          ? const []
          : _sectionIds.toList(),
      newImagePaths: _newImages,
      removeImageIds: _removals.toList(),
    );
    setState(() => _saving = true);
    try {
      final repo = ref.read(eventRepositoryProvider);
      var saved = _event == null
          ? await repo.create(draft)
          : await repo.update(_event!.id, draft);
      if (publishAfter && !saved.isPublished) {
        saved = (await repo.publish(saved.id)).event;
      }
      if (!mounted) return;
      _toast(
        publishAfter
            ? (publishWide
                  ? 'Event published to the whole institution.'
                  : 'Event published.')
            : 'Event saved.',
      );
      Navigator.of(context).pop(true);
    } on ApiException catch (e) {
      if (!mounted) return;
      _toast(e.message);
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  void _toast(String message) {
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(SnackBar(content: Text(message)));
  }

  @override
  Widget build(BuildContext context) {
    final e = _event;
    final canDelete = e != null;
    return Scaffold(
      appBar: AppBar(
        title: Text(e == null ? 'New event' : 'Edit event'),
        actions: [
          if (canDelete)
            PopupMenuButton<String>(
              onSelected: (v) async {
                switch (v) {
                  case 'publish':
                    await _save(publishAfter: true);
                    break;
                  case 'delete':
                    await _delete();
                    break;
                }
              },
              itemBuilder: (context) => [
                if (!e.isPublished)
                  const PopupMenuItem(
                    value: 'publish',
                    child: ListTile(
                      dense: true,
                      leading: Icon(Icons.rocket_launch_outlined),
                      title: Text('Publish'),
                    ),
                  ),
                const PopupMenuItem(
                  value: 'delete',
                  child: ListTile(
                    dense: true,
                    leading: Icon(Icons.delete_outline),
                    title: Text('Delete event'),
                  ),
                ),
              ],
            ),
        ],
      ),
      body: _saving
          ? const Center(child: CircularProgressIndicator())
          : ListView(
              padding: const EdgeInsets.all(12),
              children: [
                TextField(
                  controller: _title,
                  maxLength: 300,
                  decoration: const InputDecoration(
                    labelText: 'Title *',
                    border: OutlineInputBorder(),
                  ),
                ),
                TextField(
                  controller: _description,
                  minLines: 3,
                  maxLines: 6,
                  decoration: const InputDecoration(
                    labelText: 'Description',
                    border: OutlineInputBorder(),
                    alignLabelWithHint: true,
                  ),
                ),
                const SizedBox(height: 10),
                TextField(
                  controller: _venue,
                  decoration: const InputDecoration(
                    labelText: 'Venue',
                    border: OutlineInputBorder(),
                  ),
                ),
                const SizedBox(height: 12),
                FilterBar(
                  label: 'Date & time',
                  children: [
                    FilterField(
                      label: 'Starts',
                      text: _dateTimeLabel(_start),
                      onTap: _setStart,
                    ),
                    FilterField(
                      label: 'Ends',
                      text: _end == null
                          ? 'No end time'
                          : _dateTimeLabel(_end!),
                      onTap: _setEnd,
                    ),
                  ],
                ),
                const SizedBox(height: 8),
                Card(
                  margin: EdgeInsets.zero,
                  child: SwitchListTile(
                    title: const Text('Whole institution'),
                    subtitle: const Text(
                      'No audience targeting — everyone sees this event.',
                    ),
                    value: _isGlobal,
                    onChanged: (v) => setState(() => _isGlobal = v),
                  ),
                ),
                if (!_isGlobal) ...[
                  const SizedBox(height: 12),
                  _AudienceSection(
                    selectedRoles: _roleIds,
                    selectedDepartments: _deptIds,
                    selectedSections: _sectionIds,
                    onToggleRole: (id) => _toggle(_roleIds, id),
                    onToggleDepartment: (id) => _toggle(_deptIds, id),
                    onToggleSection: (id) => _toggle(_sectionIds, id),
                  ),
                ],
                const SizedBox(height: 12),
                SectionHeader(title: 'Images', dense: true),
                Card(
                  margin: EdgeInsets.zero,
                  child: Padding(
                    padding: const EdgeInsets.all(12),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        if (e != null && e.images.isNotEmpty) ...[
                          const Text(
                            'Current',
                            style: TextStyle(
                              fontWeight: FontWeight.w600,
                            ),
                          ),
                          const SizedBox(height: 8),
                          Wrap(
                            spacing: 8,
                            runSpacing: 8,
                            children: [
                              for (final img in e.images)
                                _RemoteImageTile(
                                  url: _absoluteImage(img.image),
                                  onRemove: _removals.contains(img.id)
                                      ? null
                                      : () =>
                                            setState(() => _removals.add(img.id)),
                                  removed: _removals.contains(img.id),
                                  onRestore: _removals.contains(img.id)
                                      ? () => setState(
                                            () => _removals.remove(img.id),
                                          )
                                      : null,
                                ),
                            ],
                          ),
                          const SizedBox(height: 10),
                        ],
                        if (_newImages.isNotEmpty) ...[
                          const Text(
                            'New',
                            style: TextStyle(fontWeight: FontWeight.w600),
                          ),
                          const SizedBox(height: 8),
                          Wrap(
                            spacing: 8,
                            runSpacing: 8,
                            children: [
                              for (var i = 0; i < _newImages.length; i++)
                                _LocalImageTile(
                                  path: _newImages[i],
                                  onRemove: () => setState(
                                    () => _newImages.removeAt(i),
                                  ),
                                ),
                            ],
                          ),
                          const SizedBox(height: 10),
                        ],
                        OutlinedButton.icon(
                          onPressed: _pickImages,
                          icon: const Icon(Icons.add_photo_alternate_outlined),
                          label: const Text('Add images'),
                        ),
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: 20),
                Row(
                  children: [
                    Expanded(
                      child: OutlinedButton(
                        onPressed: _saving
                            ? null
                            : () => _save(publishAfter: false),
                        child: const Text('Save'),
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: FilledButton.icon(
                        onPressed: _saving
                            ? null
                            : () => _save(publishAfter: true),
                        icon: const Icon(Icons.rocket_launch_outlined, size: 18),
                        label: Text(e == null || !e.isPublished
                            ? 'Save & publish'
                            : 'Re-publish'),
                      ),
                    ),
                  ],
                ),
                if (!_isGlobal &&
                    _roleIds.isEmpty &&
                    _deptIds.isEmpty &&
                    _sectionIds.isEmpty)
                  Padding(
                    padding: const EdgeInsets.only(top: 8),
                    child: Text(
                      'No audience selected — "Save & publish" will publish '
                      'to the whole institution.',
                      style: Theme.of(context).textTheme.bodySmall?.copyWith(
                        color: Theme.of(context).colorScheme.onSurfaceVariant,
                      ),
                    ),
                  ),
                const SizedBox(height: 24),
              ],
            ),
    );
  }

  Future<void> _delete() async {
    final e = _event;
    if (e == null) return;
    final ok = await confirmAction(
      context,
      title: 'Delete event?',
      message: '"${e.title}" will be cancelled. This cannot be undone.',
    );
    if (!ok || !mounted) return;
    try {
      await ref.read(eventRepositoryProvider).delete(e.id);
      if (!mounted) return;
      _toast('Event deleted.');
      Navigator.of(context).pop(true);
    } on ApiException catch (err) {
      if (mounted) _toast(err.message);
    }
  }

  String _dateTimeLabel(DateTime d) {
    final local = d.toLocal();
    return '${Fmt.dateFull(local)} · ${Fmt.time(local)}';
  }

  String _absoluteImage(String path) =>
      path.startsWith('http') ? path : '${AppConfig.apiOrigin}$path';

  static void _viewImage(BuildContext context, String imagePath, {required bool isLocal}) {
    showDialog<void>(
      context: context,
      builder: (_) => Dialog(
        insetPadding: const EdgeInsets.all(12),
        backgroundColor: Colors.black,
        child: Stack(
          children: [
            InteractiveViewer(
              maxScale: 5,
              child: isLocal
                  ? Image.file(
                      File(imagePath),
                      fit: BoxFit.contain,
                      errorBuilder: (_, _, _) => const SizedBox(
                        width: 300,
                        height: 300,
                        child: Icon(Icons.broken_image_outlined, color: Colors.white),
                      ),
                    )
                  : Image.network(
                      imagePath,
                      fit: BoxFit.contain,
                      errorBuilder: (_, _, _) => const SizedBox(
                        width: 300,
                        height: 300,
                        child: Icon(Icons.broken_image_outlined, color: Colors.white),
                      ),
                    ),
            ),
            Positioned(
              top: 16,
              right: 16,
              child: IconButton(
                icon: const Icon(Icons.close, color: Colors.white),
                onPressed: () => Navigator.of(context).pop(),
              ),
            ),
          ],
        ),
      ),
    );
  }

  void _toggle(Set<int> set, int id) {
    setState(() {
      if (!set.remove(id)) set.add(id);
    });
  }
}

/// Multi-select audience chips fed from `/events/audience-options/`.
class _AudienceSection extends ConsumerWidget {
  const _AudienceSection({
    required this.selectedRoles,
    required this.selectedDepartments,
    required this.selectedSections,
    required this.onToggleRole,
    required this.onToggleDepartment,
    required this.onToggleSection,
  });

  final Set<int> selectedRoles;
  final Set<int> selectedDepartments;
  final Set<int> selectedSections;
  final void Function(int) onToggleRole;
  final void Function(int) onToggleDepartment;
  final void Function(int) onToggleSection;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final options = ref.watch(eventAudienceOptionsProvider);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const SectionHeader(title: 'Audience', dense: true),
        options.when(
          loading: () => const InlineSkeleton(height: 64),
          error: (e, _) => const InlineError(
            message: 'Could not load audience options.',
          ),
          data: (o) {
            if (o.roles.isEmpty && o.departments.isEmpty && o.sections.isEmpty) {
              return const InlineEmpty(
                icon: Icons.people_outline,
                message: 'No audience options available.',
              );
            }
            return Card(
              margin: EdgeInsets.zero,
              child: Padding(
                padding: const EdgeInsets.all(12),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    _Goal('Roles', o.roles, selectedRoles, onToggleRole),
                    if (o.departments.isNotEmpty) ...[
                      const SizedBox(height: 12),
                      _Goal(
                        'Departments',
                        o.departments,
                        selectedDepartments,
                        onToggleDepartment,
                      ),
                    ],
                    if (o.sections.isNotEmpty) ...[
                      const SizedBox(height: 12),
                      _Goal(
                        'Sections',
                        o.sections,
                        selectedSections,
                        onToggleSection,
                      ),
                    ],
                  ],
                ),
              ),
            );
          },
        ),
      ],
    );
  }
}

class _Goal extends StatelessWidget {
  const _Goal(
    this.title,
    this.options,
    this.selected,
    this.onToggle,
  );

  final String title;
  final List<EventOption> options;
  final Set<int> selected;
  final void Function(int) onToggle;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          title,
          style: theme.textTheme.labelMedium?.copyWith(
            color: theme.colorScheme.onSurfaceVariant,
            fontWeight: FontWeight.w600,
          ),
        ),
        const SizedBox(height: 6),
        Wrap(
          spacing: 8,
          runSpacing: 8,
          children: [
            for (final o in options)
              FilterChip(
                label: Text(
                  o.count == null ? o.name : '${o.name} (${o.count})',
                ),
                selected: selected.contains(o.id),
                onSelected: (_) => onToggle(o.id),
              ),
          ],
        ),
      ],
    );
  }
}

class _LocalImageTile extends StatelessWidget {
  const _LocalImageTile({required this.path, required this.onRemove});

  final String path;
  final VoidCallback onRemove;

  @override
  Widget build(BuildContext context) {
    return Stack(
      children: [
        GestureDetector(
          onTap: () => _EventFormScreenState._viewImage(context, path, isLocal: true),
          child: ClipRRect(
            borderRadius: BorderRadius.circular(10),
            child: Image.file(
              File(path),
              width: 84,
              height: 84,
              fit: BoxFit.cover,
              errorBuilder: (_, _, _) => Container(
                width: 84,
                height: 84,
                color: Theme.of(context).colorScheme.surfaceContainerHighest,
                child: const Icon(Icons.broken_image_outlined),
              ),
            ),
          ),
        ),
        Positioned(
          top: 2,
          right: 2,
          child: _RoundRemove(onTap: onRemove),
        ),
      ],
    );
  }
}

class _RemoteImageTile extends StatelessWidget {
  const _RemoteImageTile({
    required this.url,
    required this.onRemove,
    this.onRestore,
    required this.removed,
  });

  final String url;
  final VoidCallback? onRemove;
  final VoidCallback? onRestore;
  final bool removed;

  @override
  Widget build(BuildContext context) {
    return Opacity(
      opacity: removed ? 0.35 : 1,
      child: Stack(
        children: [
          GestureDetector(
            onTap: removed ? null : () => _EventFormScreenState._viewImage(context, url, isLocal: false),
            child: ClipRRect(
              borderRadius: BorderRadius.circular(10),
              child: Image.network(
                url,
                width: 84,
                height: 84,
                fit: BoxFit.cover,
                errorBuilder: (_, _, _) => Container(
                  width: 84,
                  height: 84,
                  color: Theme.of(context).colorScheme.surfaceContainerHighest,
                  child: const Icon(Icons.broken_image_outlined),
                ),
              ),
            ),
          ),
          Positioned(
            top: 2,
            right: 2,
            child: removed
                ? _RestoreButton(onTap: onRestore)
                : _RoundRemove(onTap: onRemove),
          ),
        ],
      ),
    );
  }
}

class _RoundRemove extends StatelessWidget {
  const _RoundRemove({required this.onTap});

  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: onTap,
      child: Container(
        decoration: const BoxDecoration(
          color: Colors.black54,
          shape: BoxShape.circle,
        ),
        padding: const EdgeInsets.all(2),
        child: const Icon(Icons.close, size: 16, color: Colors.white),
      ),
    );
  }
}

class _RestoreButton extends StatelessWidget {
  const _RestoreButton({required this.onTap});

  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: onTap,
      child: Container(
        decoration: const BoxDecoration(
          color: Colors.black54,
          shape: BoxShape.circle,
        ),
        padding: const EdgeInsets.all(2),
        child: const Icon(
          Icons.restore,
          size: 16,
          color: Colors.white,
        ),
      ),
    );
  }
}