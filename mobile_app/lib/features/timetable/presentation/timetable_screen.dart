import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/files/file_service.dart';
import '../../../core/network/api_exception.dart';
import '../../../core/widgets/common.dart';
import '../../auth/presentation/auth_controller.dart';
import '../data/timetable_repository.dart';

/// Weekly timetable with day tabs (student + faculty views).
class TimetableScreen extends ConsumerStatefulWidget {
  const TimetableScreen({super.key, required this.isFaculty});

  final bool isFaculty;

  @override
  ConsumerState<TimetableScreen> createState() => _TimetableScreenState();
}

class _TimetableScreenState extends ConsumerState<TimetableScreen> {
  int _dayIndex = 0;
  bool _dayInitialized = false;
  String _sectionFilter = '';

  @override
  Widget build(BuildContext context) {
    final daysAsync = widget.isFaculty
        ? ref.watch(facultyTimetableProvider)
        : ref.watch(studentTimetableProvider);
    return Scaffold(
      appBar: AppBar(title: const Text('Timetable')),
      body: daysAsync.when(
        skipLoadingOnReload: true,
        skipLoadingOnRefresh: true,
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (e, _) => ErrorRetryView.fromException(
          ApiException.from(e),
          onRetry: () async => ref.invalidate(
            widget.isFaculty
                ? facultyTimetableProvider
                : studentTimetableProvider,
          ),
        ),
        data: (days) {
          // Faculty can filter the merged week by section (from their
          // allocations in the by-faculty view) or view everything.
          final allCells = [
            for (final d in days) ...d.cells,
          ];
          final sections = <String>{};
          if (widget.isFaculty) {
            for (final c in allCells) {
              final s = c.person?.trim() ?? '';
              if (s.isNotEmpty) sections.add(s);
            }
          }
          var visible = days;
          if (_sectionFilter.isNotEmpty) {
            visible = [
              for (final d in days)
                TimetableDay(
                  code: d.code,
                  cells: d.cells
                      .where((c) => c.person == _sectionFilter)
                      .toList(),
                ),
            ];
          }
          final hasAny = visible.any((d) => d.cells.isNotEmpty);
          if (!hasAny) {
            return const EmptyView(
              icon: Icons.calendar_month_outlined,
              message: 'No timetable has been published for you yet.',
            );
          }
          // Default to today's tab once; preserve user's explicit selection.
          if (!_dayInitialized) {
            final todayCode =
                TimetableDay.codeForWeekday(DateTime.now().weekday);
            final todayIdx = visible.indexWhere((d) => d.code == todayCode);
            if (todayIdx >= 0) {
              _dayIndex = todayIdx;
            }
            _dayInitialized = true;
          }
          final day = visible[_dayIndex.clamp(0, visible.length - 1)];
          return Column(
            children: [
              if (widget.isFaculty && sections.length > 1)
                Padding(
                  padding: const EdgeInsets.fromLTRB(12, 8, 12, 4),
                  child: DropdownButtonFormField<String>(
                    initialValue: _sectionFilter,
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
                        DropdownMenuItem(value: s, child: Text(s)),
                    ],
                    onChanged: (v) => setState(() => _sectionFilter = v ?? ''),
                  ),
                ),
              SizedBox(
                height: 48,
                child: ListView(
                  scrollDirection: Axis.horizontal,
                  padding: const EdgeInsets.symmetric(horizontal: 12),
                  children: [
                    for (var i = 0; i < visible.length; i++)
                      Padding(
                        padding: const EdgeInsets.only(right: 8),
                        child: ChoiceChip(
                          label: Text(visible[i].label),
                          selected: i == _dayIndex,
                          onSelected: (_) => setState(() {
                            _dayIndex = i;
                            _dayInitialized = true;
                          }),
                        ),
                      ),
                  ],
                ),
              ),
              Expanded(
                child: day.cells.isEmpty
                    ? const EmptyView(
                        icon: Icons.weekend_outlined,
                        message: 'No classes this day.',
                      )
                    : _DayList(day: day),
              ),
              const SizedBox(height: 12),
              SourceDocuments(isFaculty: widget.isFaculty),
            ],
          );
        },
      ),
    );
  }
}

/// Source documents card: shows the image/PDF files the admin imported the
/// published timetable from, opened through the authenticated download
/// endpoint. Hidden entirely when the section has no attachments.
class SourceDocuments extends ConsumerWidget {
  const SourceDocuments({super.key, required this.isFaculty});

  final bool isFaculty;

  /// File docked name per kind — PDFs must keep a `.pdf` suffix so the
  /// platform viewer picks the right handler, images keep their extension.
  static String _fileName(TimetableAttachment a, String kind) {
    final ext =
        kind == 'pdf' ? 'pdf' : _ext(a.sourceFilename, fallback: 'jpg');
    return 'timetable_${a.id}.$ext';
  }

  static String _ext(String name, {required String fallback}) {
    final dot = name.lastIndexOf('.');
    if (dot <= 0 || dot == name.length - 1) return fallback;
    final e = name.substring(dot + 1).toLowerCase();
    return e.isEmpty ? fallback : e;
  }

  Future<void> _open(
    BuildContext context,
    WidgetRef ref,
    TimetableAttachment a,
    String kind,
    int sectionId,
  ) async {
    final messenger = ScaffoldMessenger.of(context);
    
    // Show loading indicator
    showDialog<void>(
      context: context,
      barrierDismissible: false,
      builder: (_) => const Center(
        child: CircularProgressIndicator(),
      ),
    );
    
    try {
      await ref
          .read(fileServiceProvider)
          .downloadAndOpen(a.fileUrl(kind, sectionId), fileName: _fileName(a, kind));
      
      // Close loading dialog on success
      if (context.mounted) {
        Navigator.of(context).pop();
      }
    } on ApiException catch (e) {
      // Close loading dialog on error
      if (context.mounted) {
        Navigator.of(context).pop();
      }
      messenger.showSnackBar(SnackBar(content: Text(e.message)));
    }
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final attachmentsAsync = isFaculty
        ? ref.watch(facultyTimetableAttachmentsProvider)
        : ref.watch(studentTimetableAttachmentsProvider);
    return attachmentsAsync.when(
      skipLoadingOnReload: true,
      loading: () => const SizedBox.shrink(),
      error: (e, _) => const SizedBox.shrink(),
      data: (list) {
        if (list.isEmpty) return const SizedBox.shrink();
        final theme = Theme.of(context);
        final studentSectionId = isFaculty
            ? null
            : ref.watch(authUserProvider)?.studentProfile?.currentSectionId;
        return Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const SectionHeader(title: 'Source documents', dense: true),
            SizedBox(
              height: 118,
              child: ListView.separated(
                scrollDirection: Axis.horizontal,
                itemCount: list.length,
                separatorBuilder: (_, _) => const SizedBox(width: 10),
                itemBuilder: (context, i) {
                  final entry = list[i];
                  // Faculty entries carry the section that must be sent to
                  // the file endpoint's access guard.
                  final a = entry is SectionTimetableAttachment
                      ? entry.attachment
                      : entry as TimetableAttachment;
                  final sid = entry is SectionTimetableAttachment
                      ? entry.sectionId
                      : studentSectionId;
                  return SizedBox(
                    width: 180,
                    child: Card(
                      margin: EdgeInsets.zero,
                      clipBehavior: Clip.antiAlias,
                      child: Padding(
                        padding: const EdgeInsets.all(10),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Row(
                              children: [
                                Icon(
                                  a.hasImage
                                      ? Icons.image_outlined
                                      : Icons.picture_as_pdf_outlined,
                                  size: 18,
                                  color: theme.colorScheme.primary,
                                ),
                                const SizedBox(width: 6),
                                Expanded(
                                  child: Text(
                                    a.sourceFilename.isEmpty
                                        ? 'Imported timetable'
                                        : a.sourceFilename,
                                    style: theme.textTheme.labelSmall
                                        ?.copyWith(fontWeight: FontWeight.w600),
                                    maxLines: 1,
                                    overflow: TextOverflow.ellipsis,
                                  ),
                                ),
                              ],
                            ),
                            const SizedBox(height: 4),
                            Text(
                              a.academicYearLabel.isEmpty
                                  ? 'Source document'
                                  : 'Academic year ${a.academicYearLabel}',
                              style: theme.textTheme.bodySmall?.copyWith(
                                color: theme.colorScheme.onSurfaceVariant,
                              ),
                            ),
                            const Spacer(),
                            Row(
                              children: [
                                if (a.hasImage && sid != null)
                                  _OpenButton(
                                    label: 'Image',
                                    onTap: () => _open(
                                      context,
                                      ref,
                                      a,
                                      'image',
                                      sid,
                                    ),
                                  ),
                                if (a.hasPdf && sid != null)
                                  _OpenButton(
                                    label: 'PDF',
                                    onTap: () => _open(
                                      context,
                                      ref,
                                      a,
                                      'pdf',
                                      sid,
                                    ),
                                  ),
                              ],
                            ),
                          ],
                        ),
                      ),
                    ),
                  );
                },
              ),
            ),
          ],
        );
      },
    );
  }
}

/// Small text-button link inside a source-document card.
class _OpenButton extends StatelessWidget {
  const _OpenButton({required this.label, required this.onTap});

  final String label;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return InkWell(
      borderRadius: BorderRadius.circular(6),
      onTap: onTap,
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 2),
        child: Text(
          label,
          style: theme.textTheme.labelMedium?.copyWith(
            color: theme.colorScheme.primary,
            fontWeight: FontWeight.w700,
          ),
        ),
      ),
    );
  }
}
class _DayList extends StatelessWidget {
  const _DayList({required this.day});

  final TimetableDay day;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return ListView(
      padding: const EdgeInsets.all(12),
      children: [
        for (final cell in day.cells)
          Card(
            margin: const EdgeInsets.only(bottom: 10),
            child: Padding(
              padding: const EdgeInsets.all(14),
              child: Row(
                children: [
                  SizedBox(
                    // Wide enough for `09:00-10:00` at labelMedium on one line.
                    width: 78,
                    child: Text(
                      cell.slot,
                      style: theme.textTheme.labelMedium?.copyWith(
                        fontWeight: FontWeight.w700,
                        color: theme.colorScheme.primary,
                      ),
                    ),
                  ),
                  const SizedBox(width: 4),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          cell.subject,
                          style: theme.textTheme.titleSmall?.copyWith(
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                        const SizedBox(height: 2),
                        Text(
                          [
                            if (cell.code != null && cell.code!.isNotEmpty)
                              cell.code,
                            if (cell.person != null && cell.person!.isNotEmpty)
                              cell.person,
                            if (cell.room != null && cell.room!.isNotEmpty)
                              cell.room,
                          ].join(' · '),
                          style: theme.textTheme.bodySmall?.copyWith(
                            color: theme.colorScheme.onSurfaceVariant,
                          ),
                          maxLines: 2,
                          overflow: TextOverflow.ellipsis,
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
          ),
      ],
    );
  }
}
