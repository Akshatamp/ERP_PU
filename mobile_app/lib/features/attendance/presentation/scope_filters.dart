import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../academic/data/academic_repository.dart';
import '../../../core/widgets/common.dart';

/// Cascaded Academic-Year → Program → Section filter row shared by the
/// attendance summary screens (mirrors the web filter strip). Selections are
/// owned by the caller; this widget only renders the scoped options for the
/// current selection and reports changes.
///
/// Every dropdown's displayed value is clamped to exactly one item in its own
/// list, so a stale caller selection (or a missing `program_id` on the backend)
/// can never trip Flutter's `DropdownButton` value-uniqueness assertion.
class ScopeFilters extends ConsumerWidget {
  const ScopeFilters({
    super.key,
    required this.academicYearId,
    required this.programId,
    required this.sectionId,
    required this.onAcademicYearChanged,
    required this.onProgramChanged,
    required this.onSectionChanged,
    this.extraChildren = const [],
    this.label = 'Filter',
  });

  final int? academicYearId;
  final int? programId;
  final int? sectionId;
  final ValueChanged<int?> onAcademicYearChanged;
  final ValueChanged<int?> onProgramChanged;
  final ValueChanged<int?> onSectionChanged;

  /// Additional [FilterBar] children appended after the cascade (date
  /// pickers, etc.).
  final List<Widget> extraChildren;
  final String? label;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final sections = ref.watch(allocatedSectionsProvider).value ?? const [];
    final years = ref.watch(academicYearsProvider).value ?? const [];

    // Academic years present in the faculty's allocations.
    final yearIds = sections
        .map((s) => s.academicYearId)
        .whereType<int>()
        .toSet()
        .toList()
      ..sort((a, b) => b.compareTo(a));
    String yearLabel(int? id) {
      for (final y in years) {
        if (y.id == id) return y.year;
      }
      return id == null ? 'All years' : 'Year $id';
    }

    // Programs scoped by the selected year (or all when no year chosen).
    // Only sections with a real program_id contribute options — a null
    // program_id would collide with the "All" sentinel item.
    final yearSections = academicYearId == null
        ? sections
        : sections.where((s) => s.academicYearId == academicYearId);
    final programs = <({int id, String name})>[];
    for (final s in yearSections) {
      final pid = s.programId;
      if (pid != null && !programs.any((p) => p.id == pid)) {
        programs.add((
          id: pid,
          name: s.programShortName.isNotEmpty
              ? s.programShortName
              : s.programName,
        ));
      }
    }
    programs.sort((a, b) => a.name.toLowerCase().compareTo(b.name.toLowerCase()));

    // Sections scoped by year + program.
    final programSections = programId == null
        ? yearSections
        : yearSections.where((s) => s.programId == programId);

    // Clamp each selection to a value that exists in its own item list.
    final yearValue = yearIds.contains(academicYearId) ? academicYearId : null;
    final programValue =
        programs.any((p) => p.id == programId) ? programId : null;
    final sectionIds = programSections.map((s) => s.id).toSet();
    final sectionValue = sectionIds.contains(sectionId) ? sectionId : null;

    return FilterBar(
      label: label,
      children: [
        DropdownButtonFormField<int?>(
          initialValue: yearValue,
          isExpanded: true,
          decoration: const InputDecoration(
            labelText: 'Year',
            border: OutlineInputBorder(),
          ),
          items: [
            const DropdownMenuItem<int?>(value: null, child: Text('All years')),
            for (final id in yearIds)
              DropdownMenuItem<int?>(value: id, child: Text(yearLabel(id))),
          ],
          onChanged: onAcademicYearChanged,
        ),
        DropdownButtonFormField<int?>(
          initialValue: programValue,
          isExpanded: true,
          decoration: const InputDecoration(
            labelText: 'Program',
            border: OutlineInputBorder(),
          ),
          items: [
            const DropdownMenuItem<int?>(
              value: null,
              child: Text('All programs', overflow: TextOverflow.ellipsis),
            ),
            for (final p in programs)
              DropdownMenuItem<int?>(
                value: p.id,
                child: Text(p.name, overflow: TextOverflow.ellipsis),
              ),
          ],
          onChanged: onProgramChanged,
        ),
        DropdownButtonFormField<int?>(
          initialValue: sectionValue,
          isExpanded: true,
          decoration: const InputDecoration(
            labelText: 'Section',
            border: OutlineInputBorder(),
          ),
          items: [
            const DropdownMenuItem<int?>(
              value: null,
              child: Text(
                'All my sections',
                overflow: TextOverflow.ellipsis,
              ),
            ),
            for (final s in programSections)
              DropdownMenuItem<int?>(
                value: s.id,
                child: Text(
                  [
                    if (s.courseYearName.isNotEmpty) s.courseYearName,
                    if (s.name.isNotEmpty) s.name,
                  ].join(' · '),
                  overflow: TextOverflow.ellipsis,
                ),
              ),
          ],
          onChanged: onSectionChanged,
        ),
        ...extraChildren,
      ],
    );
  }
}