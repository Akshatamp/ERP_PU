import 'dart:async';

import 'package:flutter/material.dart';

import '../network/api_exception.dart';
import '../utils/formatters.dart';
import '../../theme/app_theme.dart';

/// Load-failure state with retry — mirrors the web app's error states.
class ErrorRetryView extends StatelessWidget {
  const ErrorRetryView({
    super.key,
    required this.onRetry,
    this.message,
    this.isNetworkError = false,
  });

  final FutureOr<void> Function() onRetry;
  final String? message;
  final bool isNetworkError;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(
              isNetworkError ? Icons.wifi_off_outlined : Icons.error_outline,
              size: 40,
              color: theme.colorScheme.onSurfaceVariant,
            ),
            const SizedBox(height: 12),
            Text(
              message ??
                  (isNetworkError
                      ? 'You appear to be offline.'
                      : 'Could not load this.'),
              textAlign: TextAlign.center,
              style: theme.textTheme.bodyMedium?.copyWith(
                color: theme.colorScheme.onSurfaceVariant,
              ),
            ),
            const SizedBox(height: 16),
            OutlinedButton.icon(
              onPressed: onRetry,
              icon: const Icon(Icons.refresh),
              label: const Text('Retry'),
            ),
          ],
        ),
      ),
    );
  }

  /// Convenience: build from an [ApiException].
  static ErrorRetryView fromException(
    ApiException e, {
    Key? key,
    required Future<void> Function() onRetry,
  }) {
    return ErrorRetryView(
      key: key,
      onRetry: onRetry,
      message: e.message,
      isNetworkError: e.isNetworkError,
    );
  }
}

/// Empty-data state.
class EmptyView extends StatelessWidget {
  const EmptyView({super.key, required this.icon, required this.message});

  final IconData icon;
  final String message;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(32),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(icon, size: 44, color: theme.colorScheme.outline),
            const SizedBox(height: 12),
            Text(
              message,
              textAlign: TextAlign.center,
              style: theme.textTheme.bodyMedium?.copyWith(
                color: theme.colorScheme.onSurfaceVariant,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Dashboard stat card — an independent async tile so one failed call
/// only degrades its own card (phase 2 requirement).
class StatCard extends StatelessWidget {
  const StatCard({
    super.key,
    required this.label,
    required this.value,
    required this.icon,
    this.sub,
    this.color,
    this.onTap,
    this.compact = false,
  });

  final String label;
  final String value;
  final IconData icon;
  final String? sub;
  final Color? color;
  final VoidCallback? onTap;

  /// Reduced sizing for tight grid cells (dashboard stat grids).
  final bool compact;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final cs = theme.colorScheme;
    final tint = color ?? cs.primary;

    final valueText = Text(
      value,
      style: (compact
              ? theme.textTheme.titleLarge
              : theme.textTheme.headlineSmall)
          ?.copyWith(fontWeight: FontWeight.w700),
      maxLines: 1,
      overflow: TextOverflow.ellipsis,
    );
    final labelText = Text(
      label,
      style: theme.textTheme.bodySmall?.copyWith(color: cs.onSurfaceVariant),
      maxLines: 1,
      overflow: TextOverflow.ellipsis,
    );
    final subText = sub == null
        ? null
        : Text(
            sub!,
            style: (compact
                    ? theme.textTheme.labelSmall
                    : theme.textTheme.bodySmall)
                ?.copyWith(
              color: tint,
              fontWeight: FontWeight.w600,
            ),
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
          );

    return Card(
      margin: EdgeInsets.zero,
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: onTap,
        child: Padding(
          padding: EdgeInsets.all(compact ? 4 : 12),
          child: LayoutBuilder(
            builder: (context, constraints) {
              // Rigid sizes only (no Flexible): text ellipsizes to one line,
              // so nothing ever draws over its neighbour in a tight cell.
              // Spacer only exists in bounded height (grid) to absorb
              // leftover space; it is omitted in unbounded scroll views.
              final bounded = constraints.hasBoundedHeight;

              if (compact) {
                // Two halves side-by-side: left = icon + value stacked
                // vertically (value keeps most of the width), right =
                // label (wraps to two lines instead of clipping) with the
                // optional sub below it.
                final compactLabel = Text(
                  label,
                  style: theme.textTheme.labelSmall?.copyWith(
                    color: cs.onSurfaceVariant,
                    height: 1.2,
                  ),
                  maxLines: 2,
                  overflow: TextOverflow.ellipsis,
                  textAlign: TextAlign.start,
                );
                final left = Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Container(
                      width: 24,
                      height: 24,
                      decoration: BoxDecoration(
                        color: tint.withValues(alpha: 0.16),
                        borderRadius: BorderRadius.circular(10),
                        border: Border.all(
                          color: tint.withValues(alpha: 0.18),
                          width: 0.5,
                        ),
                      ),
                      child: Icon(icon, size: 16, color: tint),
                    ),
                    const SizedBox(height: 4),
                    valueText,
                  ],
                );
                final right = Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    compactLabel,
                    if (sub != null) ...[
                      const SizedBox(height: 2),
                      subText!,
                    ],
                  ],
                );
                return Row(
                  crossAxisAlignment: CrossAxisAlignment.center,
                  children: [
                    Expanded(
                      flex: 3,
                      child: Align(
                        alignment: Alignment.centerLeft,
                        child: left,
                      ),
                    ),
                    const SizedBox(width: 4),
                    Expanded(
                      flex: 7,
                      child: Align(
                        alignment: Alignment.centerLeft,
                        child: right,
                      ),
                    ),
                  ],
                );
              }

              return Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Container(
                    width: 32,
                    height: 32,
                    decoration: BoxDecoration(
                      color: tint.withValues(alpha: 0.16),
                      borderRadius: BorderRadius.circular(12),
                      border: Border.all(
                        color: tint.withValues(alpha: 0.18),
                        width: 0.5,
                      ),
                    ),
                    child: Icon(icon, size: 18, color: tint),
                  ),
                  const SizedBox(height: 10),
                  FittedBox(
                    fit: BoxFit.scaleDown,
                    alignment: Alignment.centerLeft,
                    child: valueText,
                  ),
                  const SizedBox(height: 2),
                  labelText,
                  if (sub != null) ...[
                    const SizedBox(height: 1),
                    subText!,
                  ],
                  if (bounded) const Spacer(),
                ],
              );
            },
          ),
        ),
      ),
    );
  }
}

/// Rounded status chip (attendance/leave/assignment/marks states).
class StatusChip extends StatelessWidget {
  const StatusChip({super.key, required this.status});

  /// Raw backend value (`not_submitted`, `approved`, `pending`, ...).
  final String status;

  static Color _colorFor(String s, ColorScheme cs, AppThemeColors ac) {
    switch (s) {
      case 'present':
      case 'approved':
      case 'submitted':
      case 'published':
      case 'evaluated':
      case 'successful':
      case 'paid':
      case 'pass':
      case 'processed':
        return ac.success;
      case 'late':
      case 'pending':
      case 'partially_paid':
      case 'draft':
      case 'entered':
      case 'not_marked':
        return ac.warning;
      case 'absent':
      case 'rejected':
      case 'failed':
      case 'closed':
      case 'cancelled':
      case 'fail':
        return ac.danger;
      case 'leave':
      case 'medical_leave':
      case 'not_submitted':
      case 'scheduled':
        return ac.info;
      default:
        return cs.onSurfaceVariant;
    }
  }

  String get label {
    // Special handling for attendance statuses to show single-letter codes
    switch (status) {
      case 'present':
        return 'P';
      case 'absent':
        return 'A';
      case 'late':
        return 'L';
      case 'leave':
        return 'LV';
      case 'medical_leave':
        return 'ML';
      case 'not_marked':
        return '-';
      default:
        // For other statuses, use the default formatting
        return status
            .replaceAll('_', ' ')
            .replaceFirstMapped(RegExp('^[a-z]'), (m) => m.group(0)!.toUpperCase());
    }
  }

  @override
  Widget build(BuildContext context) {
    final cs = Theme.of(context).colorScheme;
    final ac = Theme.of(context).extension<AppThemeColors>()!;
    final color = _colorFor(status, cs, ac);
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
        color: ac.container(color),
        borderRadius: BorderRadius.circular(999),
      ),
      child: Text(
        label,
        style: TextStyle(
          color: color,
          fontSize: 12,
          fontWeight: FontWeight.w600,
        ),
      ),
    );
  }
}

/// `label : value` row used in detail cards.
class InfoRow extends StatelessWidget {
  const InfoRow({super.key, required this.label, required this.value, this.dense = false});

  final String label;
  final String value;

  /// Tighter vertical spacing for compact identity cards.
  final bool dense;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Padding(
      padding: EdgeInsets.symmetric(vertical: dense ? 2 : 4),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SizedBox(
            width: 110,
            child: Text(
              label,
              style: theme.textTheme.bodySmall?.copyWith(
                color: theme.colorScheme.onSurfaceVariant,
              ),
            ),
          ),
          Expanded(
            child: Text(
              value,
              style: theme.textTheme.bodyMedium,
              textAlign: TextAlign.right,
            ),
          ),
        ],
      ),
    );
  }
}

/// Circular percentage indicator (attendance %).
class PercentRing extends StatelessWidget {
  const PercentRing({
    super.key,
    required this.percent,
    this.size = 92,
    this.stroke = 9,
  });

  /// 0–100, null = no data.
  final double? percent;
  final double size;
  final double stroke;

  Color _color(AppThemeColors ac) {
    final p = percent ?? 0;
    if (p >= 75) return ac.success;
    if (p >= 50) return ac.warning;
    return ac.danger;
  }

  @override
  Widget build(BuildContext context) {
    final cs = Theme.of(context).colorScheme;
    final ac = Theme.of(context).extension<AppThemeColors>()!;
    final color = _color(ac);
    final p = (percent ?? 0).clamp(0.0, 100.0);
    return SizedBox(
      width: size,
      height: size,
      child: Stack(
        alignment: Alignment.center,
        children: [
          SizedBox(
            width: size,
            height: size,
            child: CircularProgressIndicator(
              value: p / 100,
              strokeWidth: stroke,
              strokeCap: StrokeCap.round,
              backgroundColor: cs.surfaceContainerHighest,
              color: percent == null ? cs.outline : color,
            ),
          ),
          Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(
                percent == null ? '—' : Fmt.percent(percent),
                style: Theme.of(context).textTheme.titleMedium?.copyWith(
                  fontWeight: FontWeight.w700,
                  color: percent == null ? cs.onSurfaceVariant : color,
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

/// Horizontal subject-attendance bar.
class AttendanceBar extends StatelessWidget {
  const AttendanceBar({
    super.key,
    required this.label,
    required this.present,
    required this.total,
    this.subtitle,
  });

  final String label;
  final int present;
  final int total;
  final String? subtitle;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final cs = theme.colorScheme;
    final pct = total == 0 ? null : present / total * 100;
    final ac = Theme.of(context).extension<AppThemeColors>()!;
    final color = pct == null
        ? Theme.of(context).colorScheme.outline
        : (pct >= 75
              ? ac.success
              : pct >= 50
              ? ac.warning
              : ac.danger);

    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 6),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Text(
                  label,
                  style: theme.textTheme.bodyMedium,
                  overflow: TextOverflow.ellipsis,
                ),
              ),
              const SizedBox(width: 8),
              Text(
                subtitle ?? (total == 0 ? 'No classes' : '$present/$total'),
                style: theme.textTheme.bodySmall?.copyWith(
                  color: color,
                  fontWeight: FontWeight.w600,
                ),
              ),
            ],
          ),
          const SizedBox(height: 6),
          ClipRRect(
            borderRadius: BorderRadius.circular(999),
            child: LinearProgressIndicator(
              value: total == 0 ? 0 : present / total,
              minHeight: 6,
              backgroundColor: cs.surfaceContainerHighest,
              color: color,
            ),
          ),
        ],
      ),
    );
  }
}

/// Section header with an optional trailing action and a leading accent
/// bar that ties every page section together visually.
class SectionHeader extends StatelessWidget {
  const SectionHeader({super.key, required this.title, this.action, this.dense = false});

  final String title;
  final Widget? action;

  /// Reduced padding + accent bar for crowded dashboard home pages.
  final bool dense;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final cs = theme.colorScheme;
    return Padding(
      padding: EdgeInsets.only(top: dense ? 12 : 20, bottom: dense ? 6 : 8),
      child: Row(
        children: [
          Container(
            width: 4,
            height: dense ? 14 : 16,
            decoration: BoxDecoration(
              color: cs.primary,
              borderRadius: BorderRadius.circular(999),
            ),
          ),
          const SizedBox(width: 8),
          Expanded(
            child: Text(
              title,
              style: theme.textTheme.titleMedium?.copyWith(
                fontWeight: FontWeight.w700,
              ),
            ),
          ),
          ?action,
        ],
      ),
    );
  }
}

/// Small horizontal list of filter choice chips driven by a value setter.
class FilterChips<T extends Object> extends StatelessWidget {
  const FilterChips({
    super.key,
    required this.choices,
    required this.selected,
    required this.onSelected,
  });

  final Map<T, String> choices;
  final T selected;
  final void Function(T) onSelected;

  @override
  Widget build(BuildContext context) {
    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      clipBehavior: Clip.none,
      child: Row(
        children: [
          for (final entry in choices.entries)
            Padding(
              padding: const EdgeInsets.only(right: 8),
              child: ChoiceChip(
                label: Text(entry.value),
                selected: entry.key == selected,
                onSelected: (_) => onSelected(entry.key),
              ),
            ),
        ],
      ),
    );
  }
}

/// Card-wrapped filter area with a consistent arrangement used by every
/// filtered page: fields sit two-per-row (one-per-row under 360 dp), each
/// expanding equally so every row spans the full bar width, and the whole
/// block never overflows on small screens.
///
/// Date pickers should be wrapped in [FilterField] so the whole tile is
/// tappable and the label animates like a form field.
class FilterBar extends StatelessWidget {
  const FilterBar({
    super.key,
    required this.children,
    this.label,
    this.padding = const EdgeInsets.all(10),
  });

  final List<Widget> children;
  final String? label;
  final EdgeInsetsGeometry padding;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Card(
      margin: EdgeInsets.zero,
      child: Padding(
        padding: padding,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            if (label != null) ...[
              Text(
                label!,
                style: theme.textTheme.labelMedium?.copyWith(
                  color: theme.colorScheme.onSurfaceVariant,
                  fontWeight: FontWeight.w700,
                  letterSpacing: 0.2,
                ),
              ),
              const SizedBox(height: 8),
            ],
            LayoutBuilder(
              builder: (context, constraints) {
                const gap = 8.0;
                // One column on very narrow screens, otherwise two fields
                // per row. Each field expands evenly, so partial rows still
                // span the full width and stay aligned.
                final perRow = constraints.maxWidth < 340 ? 1 : 2;
                final rows = <List<Widget>>[];
                for (var i = 0; i < children.length; i += perRow) {
                  rows.add(
                    children.sublist(i, (i + perRow).clamp(0, children.length)),
                  );
                }
                return Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    for (var r = 0; r < rows.length; r++) ...[
                      if (r > 0) const SizedBox(height: gap),
                      Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          for (var c = 0; c < rows[r].length; c++) ...[
                            if (c > 0) const SizedBox(width: gap),
                            Expanded(child: rows[r][c]),
                          ],
                        ],
                      ),
                    ],
                  ],
                );
              },
            ),
          ],
        ),
      ),
    );
  }
}

/// A tappable filter tile styled like a form field (used for date pickers
/// inside a [FilterBar]).
class FilterField extends StatelessWidget {
  const FilterField({
    super.key,
    required this.label,
    required this.text,
    this.onTap,
  });

  final String label;
  final String text;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(12),
      child: InputDecorator(
        decoration: InputDecoration(
          labelText: label,
          border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
          suffixIcon: const Icon(Icons.arrow_drop_down),
        ),
        child: Text(
          text,
          overflow: TextOverflow.ellipsis,
          style: Theme.of(context).textTheme.bodyMedium,
        ),
      ),
    );
  }
}

/// Rounded confirm dialog for destructive actions (delete etc.).
Future<bool> confirmAction(
  BuildContext context, {
  required String title,
  String message = 'This cannot be undone.',
  String confirmLabel = 'Delete',
}) async {
  final res = await showDialog<bool>(
    context: context,
    builder: (context) => AlertDialog(
      title: Text(title),
      content: Text(message),
      actions: [
        TextButton(
          onPressed: () => Navigator.of(context).pop(false),
          child: const Text('Cancel'),
        ),
        FilledButton(
          onPressed: () => Navigator.of(context).pop(true),
          child: Text(confirmLabel),
        ),
      ],
    ),
  );
  return res == true;
}

/// Compact loading placeholder for inline (non-fullscreen) sections.
class InlineSkeleton extends StatelessWidget {
  const InlineSkeleton({super.key, this.height = 80});

  final double height;

  @override
  Widget build(BuildContext context) {
    return Card(
      margin: EdgeInsets.zero,
      child: SizedBox(
        height: height,
        width: double.infinity,
        child: const Center(
          child: SizedBox(
            width: 22,
            height: 22,
            child: CircularProgressIndicator(strokeWidth: 2.4),
          ),
        ),
      ),
    );
  }
}

/// Compact error row for inline sections (dashboard cards).
class InlineError extends StatelessWidget {
  const InlineError({super.key, this.message = 'Could not load.'});

  final String message;

  @override
  Widget build(BuildContext context) {
    final cs = Theme.of(context).colorScheme;
    return Card(
      margin: EdgeInsets.zero,
      color: cs.errorContainer.withValues(alpha: 0.35),
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Row(
          children: [
            Icon(Icons.error_outline, size: 18, color: cs.error),
            const SizedBox(width: 8),
            Expanded(
              child: Text(
                message,
                style: Theme.of(context).textTheme.bodySmall,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Compact empty state for inline sections.
class InlineEmpty extends StatelessWidget {
  const InlineEmpty({super.key, required this.icon, required this.message});

  final IconData icon;
  final String message;

  @override
  Widget build(BuildContext context) {
    final cs = Theme.of(context).colorScheme;
    return Card(
      margin: EdgeInsets.zero,
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Row(
          children: [
            Icon(icon, size: 20, color: cs.outline),
            const SizedBox(width: 8),
            Expanded(
              child: Text(
                message,
                style: Theme.of(
                  context,
                ).textTheme.bodySmall?.copyWith(color: cs.onSurfaceVariant),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// One quick-access tile entry ([QuickActionsGrid]).
class QuickAction {
  const QuickAction({
    required this.icon,
    required this.label,
    this.onTap,
    this.color,
  });

  final IconData icon;
  final String label;
  final VoidCallback? onTap;

  /// Optional tint for the tile icon; falls back to the theme primary.
  final Color? color;
}

/// Uniform quick-actions grid used by both dashboards (student + faculty).
/// Columns adapt to screen width (3 on phones, 4 on wide screens) and every
/// tile has the same height, rounded soft card, and a labeled icon.
class QuickActionsGrid extends StatelessWidget {
  const QuickActionsGrid({super.key, required this.actions, this.columns});

  final List<QuickAction> actions;
  final int? columns;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return LayoutBuilder(
      builder: (context, constraints) {
        final cols = columns ?? (constraints.maxWidth >= 400 ? 4 : 3);
        return GridView(
          shrinkWrap: true,
          physics: const NeverScrollableScrollPhysics(),
          padding: EdgeInsets.zero,
          gridDelegate: SliverGridDelegateWithFixedCrossAxisCount(
            crossAxisCount: cols,
            mainAxisSpacing: 10,
            crossAxisSpacing: 10,
            mainAxisExtent: 88,
          ),
          children: [
            for (final a in actions)
              InkWell(
                borderRadius: BorderRadius.circular(16),
                onTap: a.onTap,
                child: Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 6,
                    vertical: 6,
                  ),
                  decoration: BoxDecoration(
                    color: theme.colorScheme.primaryContainer.withValues(
                      alpha: 0.28,
                    ),
                    borderRadius: BorderRadius.circular(16),
                    border: Border.all(
                      color: theme.colorScheme.outlineVariant.withValues(
                        alpha: 0.4,
                      ),
                    ),
                  ),
                  child: Column(
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      Container(
                        width: 34,
                        height: 34,
                        decoration: BoxDecoration(
                          color:
                              (a.color ?? theme.colorScheme.primary).withValues(
                                alpha: 0.15,
                              ),
                          borderRadius: BorderRadius.circular(10),
                        ),
                        child: Icon(
                          a.icon,
                          size: 19,
                          color: a.color ?? theme.colorScheme.primary,
                        ),
                      ),
                      const SizedBox(height: 6),
                      Text(
                        a.label,
                        maxLines: 2,
                        overflow: TextOverflow.ellipsis,
                        textAlign: TextAlign.center,
                        style: theme.textTheme.labelSmall?.copyWith(
                          fontSize: 11,
                          fontWeight: FontWeight.w600,
                          height: 1.2,
                        ),
                      ),
                    ],
                  ),
                ),
              ),
          ],
        );
      },
    );
  }
}
