import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/dio_client.dart';
import '../../../core/network/paginated.dart';

/// A leave type for the HR apply form (`/hr/leave-types/`).
class LeaveTypeRec {
  const LeaveTypeRec({required this.id, required this.name});

  final int id;
  final String name;

  factory LeaveTypeRec.fromJson(Map<String, dynamic> json) => LeaveTypeRec(
    id: json['id'] is int
        ? json['id'] as int
        : int.tryParse('${json['id']}') ?? 0,
    name: json['name']?.toString() ?? '',
  );
}

/// One leave-type balance (`/hr/leave-balance/`).
class LeaveBalanceRow {
  const LeaveBalanceRow({
    required this.leaveType,
    required this.code,
    required this.total,
    required this.used,
    required this.remaining,
  });

  final String leaveType;
  final String code;
  final double total;
  final double used;
  final double remaining;

  factory LeaveBalanceRow.fromJson(Map<String, dynamic> json) =>
      LeaveBalanceRow(
        leaveType: json['leave_type']?.toString() ?? '',
        code: json['leave_type_code']?.toString() ?? '',
        total: _dbl(json['total_days']),
        used: _dbl(json['used_days']),
        remaining: _dbl(json['remaining_days']),
      );

  static double _dbl(dynamic v) =>
      v is num ? v.toDouble() : double.tryParse('$v') ?? 0;
}

/// An HR leave application (`/hr/leave-applications/...`).
class LeaveApplication {
  const LeaveApplication({
    required this.id,
    required this.leaveTypeName,
    required this.fromDate,
    required this.toDate,
    required this.totalDays,
    required this.reason,
    required this.status,
    required this.appliedAt,
    required this.employeeName,
    required this.rejectionReason,
  });

  final int id;
  final String leaveTypeName;
  final String fromDate;
  final String toDate;
  final double totalDays;
  final String reason;
  final String status;
  final String appliedAt;
  final String employeeName;
  final String rejectionReason;

  factory LeaveApplication.fromJson(Map<String, dynamic> json) =>
      LeaveApplication(
        id: _int(json['id']),
        leaveTypeName:
            json['leave_type_name']?.toString() ??
            json['leave_type']?.toString() ??
            '',
        fromDate: json['from_date']?.toString() ?? '',
        toDate: json['to_date']?.toString() ?? '',
        totalDays: _dbl(json['total_days']),
        reason: json['reason']?.toString() ?? '',
        status: json['status']?.toString() ?? 'pending',
        appliedAt: json['applied_at']?.toString() ?? '',
        employeeName:
            json['employee_name']?.toString() ??
            (json['employee_details'] is Map
                ? json['employee_details']['full_name']?.toString() ?? ''
                : ''),
        rejectionReason: json['rejection_reason']?.toString() ?? '',
      );

  static int _int(dynamic v) => v is int ? v : int.tryParse('$v') ?? 0;

  static double _dbl(dynamic v) =>
      v is num ? v.toDouble() : double.tryParse('$v') ?? 0;
}

/// A student leave request (`/student/leaves/`).
class StudentLeaveItem {
  const StudentLeaveItem({
    required this.id,
    required this.leaveType,
    required this.fromDate,
    required this.toDate,
    required this.totalDays,
    required this.reason,
    required this.status,
    required this.appliedAt,
    required this.rejectionReason,
  });

  final int id;
  final String leaveType;
  final String fromDate;
  final String toDate;
  final double totalDays;
  final String reason;
  final String status;
  final String appliedAt;
  final String rejectionReason;

  factory StudentLeaveItem.fromJson(Map<String, dynamic> json) =>
      StudentLeaveItem(
        id: _int(json['id']),
        leaveType: json['leave_type']?.toString() ?? '',
        fromDate: json['from_date']?.toString() ?? '',
        toDate: json['to_date']?.toString() ?? '',
        totalDays: _dbl(json['total_days']) > 0
            ? _dbl(json['total_days'])
            : _daySpan(json['from_date']?.toString(), json['to_date']?.toString()),
        reason: json['reason']?.toString() ?? '',
        status: json['status']?.toString() ?? 'pending',
        appliedAt: json['applied_at']?.toString() ?? '',
        rejectionReason: json['rejection_reason']?.toString() ?? '',
      );

  static double _daySpan(String? from, String? to) {
    final f = DateTime.tryParse(from ?? '');
    final t = DateTime.tryParse(to ?? '');
    if (f == null || t == null) return 1;
    return t.difference(f).inDays + 1 > 0 ? (t.difference(f).inDays + 1).toDouble() : 1;
  }

  static int _int(dynamic v) => v is int ? v : int.tryParse('$v') ?? 0;

  static double _dbl(dynamic v) =>
      v is num ? v.toDouble() : double.tryParse('$v') ?? 0;
}

/// HR self-service + staff approval flows.
class HrRepository {
  HrRepository(this._dio);

  final Dio _dio;

  /// The logged-in employee's leave balances (bare list).
  Future<List<LeaveBalanceRow>> leaveBalance() async {
    final res = await _dio.get('/hr/leave-balance/');
    final list = res.data is List ? res.data as List : const [];
    return list
        .whereType<Map<String, dynamic>>()
        .map(LeaveBalanceRow.fromJson)
        .toList(growable: false);
  }

  /// The logged-in employee's leave applications (bare list).
  Future<List<LeaveApplication>> myLeaves() async {
    final res = await _dio.get('/hr/leave-applications/my-leaves/');
    final list = res.data is List ? res.data as List : const [];
    return list
        .whereType<Map<String, dynamic>>()
        .map(LeaveApplication.fromJson)
        .toList(growable: false);
  }

  /// Leave types for the apply form (paginated endpoint).
  Future<List<LeaveTypeRec>> leaveTypes() => fetchAllPages(
    _dio,
    '/hr/leave-types/',
    fromJson: LeaveTypeRec.fromJson,
  );

  /// Applies for leave (employee is resolved server-side).
  Future<void> applyLeave({
    required String leaveTypeId,
    required String fromDateIso,
    required String toDateIso,
    required String totalDays,
    required String reason,
    String contact = '',
  }) async {
    await _dio.post(
      '/hr/leave-applications/',
      data: {
        'leave_type': int.tryParse(leaveTypeId) ?? leaveTypeId,
        'from_date': fromDateIso,
        'to_date': toDateIso,
        'total_days': totalDays,
        'reason': reason,
        if (contact.isNotEmpty) 'contact_during_leave': contact,
      },
    );
  }

  /// HR leave applications awaiting the caller's approval (HOD/principal
  /// see their scope; a plain faculty gets an empty list or 403 → caller
  /// degrades to "none").
  Future<List<LeaveApplication>> pendingApprovals() => fetchAllPages(
    _dio,
    '/hr/leave-applications/pending-approvals/',
    fromJson: LeaveApplication.fromJson,
  );

  /// Approves/rejects an HR leave application.
  Future<void> decideLeave({
    required int id,
    required bool approve,
    String rejectionReason = '',
  }) => _dio.post(
    approve
        ? '/hr/leave-applications/$id/approve/'
        : '/hr/leave-applications/$id/reject/',
    data: approve ? {} : {'rejection_reason': rejectionReason},
  );

  /// Student leave requests for sections the caller mentors (class
  /// teachers). Empty for everyone else.
  Future<List<LeaveApplication>> pendingStudentLeaves() => _studentLeavesPage();

  Future<List<LeaveApplication>> _studentLeavesPage() async {
    final res = await _dio.get(
      '/student/leaves/pending/',
      queryParameters: {'page_size': 100},
    );
    final list = res.data is List
        ? res.data as List
        : (res.data is Map && res.data['results'] is List
              ? res.data['results'] as List
              : const []);
    return [
      for (final row in list.whereType<Map<String, dynamic>>())
        LeaveApplication(
          id: row['id'] is int
              ? row['id'] as int
              : int.tryParse('${row['id']}') ?? 0,
          leaveTypeName: row['leave_type']?.toString() ?? '',
          fromDate: row['from_date']?.toString() ?? '',
          toDate: row['to_date']?.toString() ?? '',
          totalDays: LeaveApplication._dbl(row['total_days']),
          reason: row['reason']?.toString() ?? '',
          status: row['status']?.toString() ?? 'pending',
          appliedAt: row['applied_at']?.toString() ?? '',
          employeeName: row['student_name']?.toString() ?? '',
          rejectionReason: row['rejection_reason']?.toString() ?? '',
        ),
    ];
  }

  /// Approves/rejects a student leave (class teacher only).
  Future<void> decideStudentLeave({
    required int id,
    required bool approve,
    String rejectionReason = '',
  }) => _dio.patch(
    approve ? '/student/leaves/$id/approve/' : '/student/leaves/$id/reject/',
    data: approve ? {} : {'rejection_reason': rejectionReason},
  );

  /// The logged-in employee's payslips, newest first.
  ///
  /// The endpoint ignores `ordering` (no OrderingFilter server-side), so
  /// the list is sorted client-side by `generated_at`.
  Future<List<PayslipItem>> payslips() async {
    final items = await fetchAllPages(
      _dio,
      '/hr/payslips/',
      fromJson: PayslipItem.fromJson,
    );
    return sortPayslipsNewestFirst(items);
  }

  /// The current student's own leave requests (paginated endpoint).
  Future<List<StudentLeaveItem>> myStudentLeaves() => fetchAllPages(
    _dio,
    '/student/leaves/',
    fromJson: StudentLeaveItem.fromJson,
  );

  /// Applies for a student leave (student resolved server-side; total_days
  /// is computed in `StudentLeaveSerializer.validate` / `StudentLeave.save`).
  /// An optional supporting document is sent as multipart when provided.
  Future<void> applyStudentLeave({
    required String leaveType,
    required String fromDateIso,
    required String toDateIso,
    required String reason,
    String contact = '',
    String address = '',
    String documentPath = '',
  }) async {
    final hasDoc = documentPath.isNotEmpty;
    if (!hasDoc) {
      await _dio.post('/student/leaves/', data: {
        'leave_type': leaveType,
        'from_date': fromDateIso,
        'to_date': toDateIso,
        'reason': reason,
        'contact_number': contact,
        if (address.isNotEmpty) 'address_during_leave': address,
      });
      return;
    }
    final form = FormData();
    form.fields.addAll([
      MapEntry('leave_type', leaveType),
      MapEntry('from_date', fromDateIso),
      MapEntry('to_date', toDateIso),
      MapEntry('reason', reason),
      MapEntry('contact_number', contact),
      if (address.isNotEmpty) MapEntry('address_during_leave', address),
    ]);
    form.files.add(MapEntry('document', await MultipartFile.fromFile(documentPath)));
    await _dio.post('/student/leaves/', data: form);
  }

  /// Cancels one of the student's own pending leaves. The detail view's
  /// `perform_update` honours `status = cancelled` for the owner.
  Future<void> cancelStudentLeave(int id) => _dio.patch(
    '/student/leaves/$id/',
    data: {'status': 'cancelled'},
  );
}

final hrRepositoryProvider = Provider<HrRepository>((ref) {
  ref.keepAlive();
  return HrRepository(ref.watch(dioProvider));
});

/// Faculty's own leave balances.
final leaveBalanceProvider = FutureProvider<List<LeaveBalanceRow>>((ref) {
  ref.keepAlive();
  return ref.watch(hrRepositoryProvider).leaveBalance();
});

/// Faculty's own leave applications.
final myLeavesProvider = FutureProvider<List<LeaveApplication>>((ref) {
  ref.keepAlive();
  return ref.watch(hrRepositoryProvider).myLeaves();
});

/// Payslips for the logged-in employee.
final payslipsProvider = FutureProvider<List<PayslipItem>>((ref) {
  ref.keepAlive();
  return ref.watch(hrRepositoryProvider).payslips();
});

/// The current student's leave requests.
final myStudentLeavesProvider = FutureProvider<List<StudentLeaveItem>>((ref) {
  ref.keepAlive();
  return ref.watch(hrRepositoryProvider).myStudentLeaves();
});

/// Leave types for the HR apply form.
final hrLeaveTypesProvider = FutureProvider<List<LeaveTypeRec>>((ref) {
  ref.keepAlive();
  return ref.watch(hrRepositoryProvider).leaveTypes();
});

class PayslipItem {
  const PayslipItem({
    required this.id,
    required this.number,
    required this.month,
    required this.year,
    required this.netSalary,
    required this.status,
    required this.employeeName,
    required this.generatedAt,
  });

  final int id;
  final String number;

  /// 1–12 (from the linked payroll).
  final int month;
  final int year;
  final double netSalary;
  final String status;
  final String employeeName;
  final String generatedAt;

  factory PayslipItem.fromJson(Map<String, dynamic> json) => PayslipItem(
    id: _int(json['id']),
    number: json['payslip_number']?.toString() ?? '',
    month: _int(json['month']),
    year: _int(json['year']),
    netSalary: _dbl(json['net_salary']),
    status: json['status']?.toString() ?? '',
    employeeName: json['employee_details'] is Map
        ? json['employee_details']['full_name']?.toString() ?? ''
        : '',
    generatedAt: json['generated_at']?.toString() ?? '',
  );

  static int _int(dynamic v) => v is int ? v : int.tryParse('$v') ?? 0;

  static double _dbl(dynamic v) =>
      v is num ? v.toDouble() : double.tryParse('$v') ?? 0;
}

/// Orders payslips newest-first by `generated_at` (ISO-8601 strings
/// compare correctly; falls back to string comparison when the format
/// deviates).
List<PayslipItem> sortPayslipsNewestFirst(List<PayslipItem> items) {
  final list = [...items];
  list.sort((a, b) {
    final da = DateTime.tryParse(a.generatedAt);
    final db = DateTime.tryParse(b.generatedAt);
    if (da != null && db != null) return db.compareTo(da);
    return b.generatedAt.compareTo(a.generatedAt);
  });
  return list;
}
