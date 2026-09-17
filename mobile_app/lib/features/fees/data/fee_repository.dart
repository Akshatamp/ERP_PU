import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/files/file_service.dart';
import '../../../core/network/dio_client.dart';

/// One payment row (`FeePaymentSerializer`).
class FeePaymentItem {
  const FeePaymentItem({
    required this.id,
    required this.amount,
    required this.paymentDate,
    required this.mode,
    required this.componentName,
    required this.receiptUrl,
    required this.receiptNumber,
    required this.yearNumber,
  });

  final int id;
  final double amount;
  final String paymentDate;
  final String mode;

  /// Fee component the payment went to ("Tuition Fee").
  final String componentName;
  final String receiptNumber;
  final String receiptUrl;

  /// Course year this payment belongs to (null when unscoped).
  final int? yearNumber;

  factory FeePaymentItem.fromJson(Map<String, dynamic> json) => FeePaymentItem(
    id: _int(json['id']),
    // `FeePaymentSerializer` exposes the paid amount as `amount_paid`
    // (the model has no `amount` field).
    amount: _dbl(json['amount_paid'] ?? json['amount']),
    paymentDate: json['payment_date']?.toString() ?? '',
    mode: json['payment_mode']?.toString() ?? '',
    componentName: json['component_name']?.toString() ?? '',
    receiptNumber: json['receipt_number']?.toString() ?? '',
    receiptUrl: '/fees/fee-payments/${_int(json['id'])}/receipt-pdf/',
    yearNumber: _year(json['year_number']),
  );

  static int? _year(dynamic v) =>
      v is num ? v.toInt() : (v == null ? null : int.tryParse('$v'));

  static int _int(dynamic v) => v is int ? v : int.tryParse('$v') ?? 0;

  static double _dbl(dynamic v) =>
      v is num ? v.toDouble() : double.tryParse('$v') ?? 0;
}

/// One fee assignment row (`FeeAssignmentSerializer`) — a single component
/// for one course year, carrying its final amount, concession and balance.
class FeeAssignmentItem {
  const FeeAssignmentItem({
    required this.id,
    required this.componentName,
    required this.yearNumber,
    required this.yearLabel,
    required this.finalAmount,
    required this.originalAmount,
    required this.concessionAmount,
    required this.concessionReason,
    required this.dueDate,
    required this.status,
    required this.paidAmount,
    required this.remainingBalance,
  });

  final int id;
  final String componentName;

  /// Course year (1, 2, ...) this assignment belongs to.
  final int? yearNumber;
  final String yearLabel;

  /// Amount actually payable (after concession).
  final double finalAmount;

  /// Amount before any concession — the struck-through price.
  final double originalAmount;
  final double concessionAmount;
  final String concessionReason;
  final String dueDate;
  final String status;

  /// Paid so far against this assignment.
  final double paidAmount;
  final double remainingBalance;

  double get balance => remainingBalance > 0
      ? remainingBalance
      : finalAmount - paidAmount;

  factory FeeAssignmentItem.fromJson(Map<String, dynamic> json) =>
      FeeAssignmentItem(
        id: _int(json['id']),
        componentName: json['component_name']?.toString() ?? 'Fee',
        yearNumber: _year(json['year_number']),
        yearLabel: json['year_label']?.toString() ?? '',
        finalAmount: _dbl(json['amount']),
        originalAmount: _dbl(json['original_amount'] ?? json['amount']),
        concessionAmount: _dbl(json['concession_amount']),
        concessionReason: json['concession_reason']?.toString() ?? '',
        dueDate: json['due_date']?.toString() ?? '',
        status: json['status']?.toString() ?? 'pending',
        paidAmount: _dbl(json['paid_amount']),
        remainingBalance: _dbl(json['remaining_balance']),
      );

  static int? _year(dynamic v) =>
      v is num ? v.toInt() : (v == null ? null : int.tryParse('$v'));

  static int _int(dynamic v) => v is int ? v : int.tryParse('$v') ?? 0;

  static double _dbl(dynamic v) =>
      v is num ? v.toDouble() : double.tryParse('$v') ?? 0;
}

/// Per-course-year totals used by the Year 1 / Year 2 toggle
/// (`student-summary.year_stats`).
class FeeYearStat {
  const FeeYearStat({
    required this.yearNumber,
    required this.yearLabel,
    required this.assigned,
    required this.paid,
    required this.refunded,
    required this.balance,
  });

  final int yearNumber;
  final String yearLabel;
  final double assigned;
  final double paid;
  final double refunded;
  final double balance;
}

/// Student fee summary (`/fees/fee-payments/student-summary/`).
class FeeSummary {
  const FeeSummary({
    required this.totalAssigned,
    required this.totalPaid,
    required this.totalRefunded,
    required this.totalBalance,
    required this.currentYearNumber,
    required this.assignments,
    required this.yearStats,
    required this.payments,
  });

  final double totalAssigned;
  final double totalPaid;
  final double totalRefunded;
  final double totalBalance;

  /// The student's current course year (drives the default toggle).
  final int? currentYearNumber;

  /// Per-component assignments across all years.
  final List<FeeAssignmentItem> assignments;

  /// Per-course-year totals (sorted ascending by year number).
  final List<FeeYearStat> yearStats;
  final List<FeePaymentItem> payments;

  factory FeeSummary.fromJson(Map<String, dynamic> json) => FeeSummary(
    totalAssigned: _dbl(json['total_assigned'] ?? json['total_fee']),
    totalPaid: _dbl(json['total_paid']),
    totalRefunded: _dbl(json['total_refunded']),
    totalBalance: _dbl(json['total_balance'] ?? json['total_pending']),
    currentYearNumber: _year(json['current_year_number']),
    assignments: [
      for (final row in ((json['fee_assignments'] as List?) ?? const []))
        if (row is Map<String, dynamic>) FeeAssignmentItem.fromJson(row),
    ],
    yearStats: _yearStats(json['year_stats']),
    payments: [
      for (final row in ((json['payments'] as List?) ?? const []))
        if (row is Map<String, dynamic>) FeePaymentItem.fromJson(row),
    ],
  );

  /// Stats for a selected year (null when no stats exist for it).
  FeeYearStat? statFor(int year) {
    for (final s in yearStats) {
      if (s.yearNumber == year) return s;
    }
    return null;
  }

  static List<FeeYearStat> _yearStats(Object? raw) {
    if (raw is! Map) return const [];
    final out = <FeeYearStat>[];
    raw.forEach((key, value) {
      if (value is! Map) return;
      final year = int.tryParse('$key');
      if (year == null) return;
      out.add(
        FeeYearStat(
          yearNumber: year,
          yearLabel: value['year_label']?.toString() ?? 'Year $year',
          assigned: _dbl(value['total_assigned']),
          paid: _dbl(value['total_paid']),
          refunded: _dbl(value['total_refunded']),
          balance: _dbl(value['total_balance'] ?? 0),
        ),
      );
    });
    out.sort((a, b) => a.yearNumber.compareTo(b.yearNumber));
    return out;
  }

  static int? _year(dynamic v) =>
      v is num ? v.toInt() : (v == null ? null : int.tryParse('$v'));

  static double _dbl(dynamic v) =>
      v is num ? v.toDouble() : double.tryParse('$v') ?? 0;
}

/// Student fees.
class FeeRepository {
  FeeRepository(this._dio, this._files);

  final Dio _dio;
  final FileService _files;

  /// Auto-scoped for students; staff must pass `studentId`.
  Future<FeeSummary> summary({int? studentId}) async {
    final res = await _dio.get(
      '/fees/fee-payments/student-summary/',
      queryParameters: {'student_id': ?studentId},
    );
    return FeeSummary.fromJson(Map<String, dynamic>.from(res.data as Map));
  }

  /// Opens the receipt PDF for a payment.
  Future<void> openReceipt(FeePaymentItem p) => _files.downloadAndOpen(
    p.receiptUrl,
    fileName:
        'receipt_${p.receiptNumber.isNotEmpty ? p.receiptNumber : p.id}.pdf',
  );
}

final feeRepositoryProvider = Provider<FeeRepository>((ref) {
  ref.keepAlive();
  return FeeRepository(ref.watch(dioProvider), ref.watch(fileServiceProvider));
});

/// The current student's fee summary.
final myFeeSummaryProvider = FutureProvider<FeeSummary>((ref) {
  ref.keepAlive();
  return ref.watch(feeRepositoryProvider).summary();
});
