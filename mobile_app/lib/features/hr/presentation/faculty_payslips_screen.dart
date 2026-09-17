import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/files/file_service.dart';
import '../../../core/network/api_exception.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/widgets/common.dart';
import '../data/hr_repository.dart';

const _monthNames = [
  '',
  'January',
  'February',
  'March',
  'April',
  'May',
  'June',
  'July',
  'August',
  'September',
  'October',
  'November',
  'December',
];

/// The logged-in employee's payslips with PDF download, filterable by
/// month and year.
class FacultyPayslipsScreen extends ConsumerStatefulWidget {
  const FacultyPayslipsScreen({super.key});

  @override
  ConsumerState<FacultyPayslipsScreen> createState() =>
      _FacultyPayslipsScreenState();
}

class _FacultyPayslipsScreenState extends ConsumerState<FacultyPayslipsScreen> {
  int? _month;
  int? _year;

  @override
  Widget build(BuildContext context) {
    final payslips = ref.watch(payslipsProvider);
    return Scaffold(
      appBar: AppBar(title: const Text('Payslips')),
      body: payslips.when(
        skipLoadingOnReload: true,
        skipLoadingOnRefresh: true,
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (e, _) => ListView(
          children: [
            const SizedBox(height: 80),
            ErrorRetryView.fromException(
              ApiException.from(e),
              onRetry: () async => ref.invalidate(payslipsProvider),
            ),
          ],
        ),
        data: (list) {
          final years = <int>[];
          for (final p in list) {
            if (!years.contains(p.year)) years.add(p.year);
          }
          years.sort((a, b) => b.compareTo(a));
          final filtered = list
              .where(
                (p) =>
                    (_month == null || p.month == _month) &&
                    (_year == null || p.year == _year),
              )
              .toList();
          return Column(
            children: [
              Padding(
                padding: const EdgeInsets.fromLTRB(12, 10, 12, 4),
                child: FilterBar(
                  children: [
                    DropdownButtonFormField<int?>(
                      initialValue: _month,
                      isExpanded: true,
                      decoration: const InputDecoration(
                        labelText: 'Month',
                        border: OutlineInputBorder(),
                      ),
                      items: [
                        const DropdownMenuItem<int?>(
                          value: null,
                          child: Text('Any month'),
                        ),
                        for (var m = 1; m <= 12; m++)
                          DropdownMenuItem<int?>(
                            value: m,
                            child: Text(_monthNames[m]),
                          ),
                      ],
                      onChanged: (v) => setState(() => _month = v),
                    ),
                    DropdownButtonFormField<int?>(
                      initialValue: _year,
                      isExpanded: true,
                      decoration: const InputDecoration(
                        labelText: 'Year',
                        border: OutlineInputBorder(),
                      ),
                      items: [
                        const DropdownMenuItem<int?>(
                          value: null,
                          child: Text('Any year'),
                        ),
                        for (final y in years)
                          DropdownMenuItem<int?>(
                            value: y,
                            child: Text('$y'),
                          ),
                      ],
                      onChanged: (v) => setState(() => _year = v),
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
                                    _month != null ||
                                    _year != null
                                ? 60
                                : 120,
                          ),
                          EmptyView(
                            icon: Icons.receipt_long_outlined,
                            message: list.isEmpty
                                ? 'No payslips generated yet.'
                                : 'No payslips match this filter.',
                          ),
                        ],
                      )
                    : RefreshIndicator(
                        onRefresh: () async => ref.invalidate(payslipsProvider),
                        child: ListView.separated(
                          padding: const EdgeInsets.all(12),
                          itemCount: filtered.length,
                          separatorBuilder: (_, _) => const SizedBox(height: 8),
                          itemBuilder: (context, i) {
                            final p = filtered[i];
                            final monthLabel =
                                '${_monthNames[p.month.clamp(1, 12)]} ${p.year}';
                            return Card(
                              margin: EdgeInsets.zero,
                              child: ListTile(
                                leading: const Icon(
                                  Icons.receipt_long_outlined,
                                ),
                                title: Text(
                                  monthLabel,
                                  style: const TextStyle(
                                    fontWeight: FontWeight.w600,
                                  ),
                                ),
                                subtitle: Text(
                                  '${p.number.isEmpty ? 'Payslip' : p.number}'
                                  '${p.status.isEmpty ? '' : ' · ${p.status}'}',
                                ),
                                trailing: Row(
                                  mainAxisSize: MainAxisSize.min,
                                  children: [
                                    Text(
                                      Fmt.money(p.netSalary),
                                      style: Theme.of(context)
                                          .textTheme
                                          .titleSmall
                                          ?.copyWith(
                                            fontWeight: FontWeight.w700,
                                          ),
                                    ),
                                    TextButton(
                                      style: TextButton.styleFrom(
                                        visualDensity: VisualDensity.compact,
                                        padding: const EdgeInsets.symmetric(
                                          horizontal: 8,
                                        ),
                                      ),
                                      onPressed: () => _openPdf(p.id),
                                      child: const Text('PDF'),
                                    ),
                                  ],
                                ),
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

  Future<void> _openPdf(int id) async {
    final messenger = ScaffoldMessenger.of(context);
    try {
      await ref
          .read(fileServiceProvider)
          .downloadAndOpen(
            '/hr/payslips/$id/pdf/',
            fileName: 'payslip_$id.pdf',
          );
    } on ApiException catch (e) {
      messenger.showSnackBar(SnackBar(content: Text(e.message)));
    } catch (_) {
      messenger.showSnackBar(
        const SnackBar(content: Text('Could not open the payslip.')),
      );
    }
  }
}