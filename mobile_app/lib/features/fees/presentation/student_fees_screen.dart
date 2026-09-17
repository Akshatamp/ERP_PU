import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_exception.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/widgets/common.dart';
import '../data/fee_repository.dart';

/// Student fees: summary cards + component breakdown with a Year 1 / Year 2
/// toggle, concessions, and payment history with receipt PDFs.
class StudentFeesScreen extends ConsumerStatefulWidget {
  const StudentFeesScreen({super.key});

  @override
  ConsumerState<StudentFeesScreen> createState() => _StudentFeesScreenState();
}

class _StudentFeesScreenState extends ConsumerState<StudentFeesScreen> {
  int? _year;

  @override
  Widget build(BuildContext context) {
    final fees = ref.watch(myFeeSummaryProvider);
    final theme = Theme.of(context);
    final cs = theme.colorScheme;
    return Scaffold(
      appBar: AppBar(title: const Text('Fees')),
      body: fees.when(
        skipLoadingOnReload: true,
        skipLoadingOnRefresh: true,
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (e, _) => ListView(
          children: [
            const SizedBox(height: 80),
            ErrorRetryView.fromException(
              ApiException.from(e),
              onRetry: () async => ref.invalidate(myFeeSummaryProvider),
            ),
          ],
        ),
        data: (s) {
          final years = _years(s);
          final selected = _year ?? s.currentYearNumber;
          final usingYear =
              selected != null && years.contains(selected) && years.length > 1;
          // Totals scoped to years up to the student's current year. The backend
          // ships the same scope, but this also guards against a stale/unscoped
          // cached response showing a Year-1 student Year-2 dues.
          final maxYear = s.currentYearNumber;
          final scopedStats = [
            for (final y in s.yearStats)
              if (maxYear == null || y.yearNumber <= maxYear) y,
          ];
          final stat = selected == null ? null : s.statFor(selected);
          final assigned = usingYear
              ? (stat?.assigned ?? 0)
              : _sum(scopedStats, (y) => y.assigned);
          final paid = usingYear
              ? (stat?.paid ?? 0)
              : _sum(scopedStats, (y) => y.paid);
          final refunded = usingYear
              ? (stat?.refunded ?? 0)
              : _sum(scopedStats, (y) => y.refunded);
          final balance = usingYear
              ? (stat?.balance ?? 0)
              : _sum(scopedStats, (y) => y.balance);
          final paidPct = assigned == 0 ? null : (paid / assigned * 100);

          final components = s.assignments
              .where(
                (a) =>
                    selected == null ||
                    a.yearNumber == null ||
                    a.yearNumber == selected,
              )
              .toList();
          final payments = s.payments.where((p) {
            if (selected == null) return true;
            return p.yearNumber == null || p.yearNumber == selected;
          }).toList();

          return RefreshIndicator(
            onRefresh: () async => ref.invalidate(myFeeSummaryProvider),
            child: ListView(
              padding: const EdgeInsets.all(12),
              children: [
                if (years.length > 1) ...[
                  FilterChips<int>(
                    choices: {
                      for (final y in years) y: 'Year $y',
                    },
                    selected: selected ?? -1,
                    onSelected: (y) => setState(
                      () => _year = y == -1 ? null : y,
                    ),
                  ),
                  const SizedBox(height: 12),
                ],
                Card(
                  margin: EdgeInsets.zero,
                  child: Padding(
                    padding: const EdgeInsets.all(16),
                    child: Column(
                      children: [
                        Row(
                          children: [
                            PercentRing(percent: paidPct, size: 84),
                            const SizedBox(width: 16),
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  InfoRow(
                                    label: usingYear
                                        ? 'Assigned (Year $selected)'
                                        : 'Assigned',
                                    value: Fmt.money(assigned),
                                  ),
                                  InfoRow(
                                    label: 'Paid',
                                    value: Fmt.money(paid),
                                  ),
                                  InfoRow(
                                    label: 'Refunded',
                                    value: Fmt.money(refunded),
                                  ),
                                  InfoRow(
                                    label: 'Balance',
                                    value: Fmt.money(balance),
                                  ),
                                ],
                              ),
                            ),
                          ],
                        ),
                      ],
                    ),
                  ),
                ),
                SectionHeader(
                  title: 'Fee components',
                  action: usingYear
                      ? Text(
                          'Year $selected',
                          style: theme.textTheme.bodySmall?.copyWith(
                            color: cs.onSurfaceVariant,
                            fontWeight: FontWeight.w600,
                          ),
                        )
                      : null,
                ),
                if (components.isEmpty)
                  InlineEmpty(
                    icon: Icons.receipt_long_outlined,
                    message: years.isEmpty
                        ? 'No fee components for your current year yet.'
                        : 'No fee components for this year.',
                  )
                else
                  ...components.map((a) => _ComponentCard(a: a)),
                SectionHeader(title: 'Payment history'),
                if (payments.isEmpty)
                  const InlineEmpty(
                    icon: Icons.receipt_long_outlined,
                    message: 'No payments recorded yet.',
                  )
                else
                  ...payments.map(
                    (p) => Card(
                      margin: const EdgeInsets.only(bottom: 8),
                      child: ListTile(
                        leading: const Icon(Icons.receipt_long_outlined),
                        title: Text(
                          p.componentName.isEmpty
                              ? 'Fee payment'
                              : p.componentName,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                        ),
                        subtitle: Text(
                          '${Fmt.date(p.paymentDate)}'
                          '${p.mode.isEmpty ? '' : ' · ${p.mode}'}'
                          '${p.receiptNumber.isEmpty ? '' : ' · #${p.receiptNumber}'}',
                        ),
                        trailing: Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            Text(
                              Fmt.money(p.amount),
                              style: theme.textTheme.titleSmall?.copyWith(
                                fontWeight: FontWeight.w700,
                                color: cs.primary,
                              ),
                            ),
                            TextButton(
                              style: TextButton.styleFrom(
                                visualDensity: VisualDensity.compact,
                                padding: const EdgeInsets.symmetric(
                                  horizontal: 8,
                                ),
                              ),
                              onPressed: () => _openReceipt(context, ref, p),
                              child: const Text('Receipt'),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ),
              ],
            ),
          );
        },
      ),
    );
  }

  static double _sum(
    List<FeeYearStat> stats,
    double Function(FeeYearStat) pick,
  ) =>
      stats.fold(0, (total, y) => total + pick(y));

  static bool _withinCurrentYear(int? maxYear, int? y) =>
      y == null || maxYear == null || y <= maxYear;

  static List<int> _years(FeeSummary s) {
    final maxYear = s.currentYearNumber;
    final fromStats = [
      for (final y in s.yearStats)
        if (_withinCurrentYear(maxYear, y.yearNumber)) y.yearNumber,
    ];
    if (fromStats.isNotEmpty) return fromStats;
    final fromAssignments = {
      for (final a in s.assignments)
        if (a.yearNumber != null && _withinCurrentYear(maxYear, a.yearNumber))
          a.yearNumber!,
    }.toList()..sort();
    return fromAssignments;
  }

  Future<void> _openReceipt(
    BuildContext context,
    WidgetRef ref,
    FeePaymentItem p,
  ) async {
    final messenger = ScaffoldMessenger.of(context);
    try {
      await ref.read(feeRepositoryProvider).openReceipt(p);
    } on ApiException catch (e) {
      messenger.showSnackBar(SnackBar(content: Text(e.message)));
    } catch (_) {
      messenger.showSnackBar(
        const SnackBar(content: Text('Could not open the receipt.')),
      );
    }
  }
}

/// One fee component with concession info, status and balance.
class _ComponentCard extends StatelessWidget {
  const _ComponentCard({required this.a});

  final FeeAssignmentItem a;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final cs = theme.colorScheme;
    final money = Fmt.money(a.finalAmount);
    return Card(
      margin: const EdgeInsets.only(bottom: 8),
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    a.componentName,
                    style: theme.textTheme.titleSmall?.copyWith(
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  if (a.dueDate.isNotEmpty) ...[
                    const SizedBox(height: 2),
                    Text(
                      'Due ${Fmt.date(a.dueDate)}',
                      style: theme.textTheme.bodySmall?.copyWith(
                        color: cs.onSurfaceVariant,
                      ),
                    ),
                  ],
                  if (a.concessionAmount > 0) ...[
                    const SizedBox(height: 6),
                    Row(
                      children: [
                        Icon(
                          Icons.sell_outlined,
                          size: 14,
                          color: cs.primary,
                        ),
                        const SizedBox(width: 4),
                        Expanded(
                          child: Text(
                            'Concession ${Fmt.money(a.concessionAmount)}'
                            '${a.concessionReason.isEmpty ? '' : ' — ${a.concessionReason}'}',
                            style: theme.textTheme.bodySmall?.copyWith(
                              color: cs.primary,
                              fontWeight: FontWeight.w600,
                            ),
                          ),
                        ),
                      ],
                    ),
                  ],
                ],
              ),
            ),
            const SizedBox(width: 12),
            Column(
              crossAxisAlignment: CrossAxisAlignment.end,
              children: [
                StatusChip(status: a.status),
                const SizedBox(height: 6),
                if (a.concessionAmount > 0)
                  Text(
                    Fmt.money(a.originalAmount),
                    style: theme.textTheme.bodySmall?.copyWith(
                      color: cs.onSurfaceVariant,
                      decoration: TextDecoration.lineThrough,
                    ),
                  ),
                Text(
                  money,
                  style: theme.textTheme.titleSmall?.copyWith(
                    fontWeight: FontWeight.w700,
                  ),
                ),
                Text(
                  'Paid ${Fmt.money(a.paidAmount)}',
                  style: theme.textTheme.bodySmall?.copyWith(
                    color: cs.onSurfaceVariant,
                  ),
                ),
                if (a.balance > 0)
                  Text(
                    'Due ${Fmt.money(a.balance)}',
                    style: theme.textTheme.bodySmall?.copyWith(
                      color: Theme.of(context).colorScheme.error,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}