import 'dart:convert';

import 'package:dio/dio.dart';

/// Unified API error surfaced to the UI layer.
class ApiException implements Exception {
  ApiException(this.message, {this.statusCode, this.data});

  final String message;
  final int? statusCode;
  final dynamic data;

  /// True when the request never reached the server (offline, timeout).
  bool get isNetworkError => statusCode == null;

  /// Tolerant conversion for anything an async provider can surface —
  /// raw `DioException`s from repositories, already-converted
  /// [ApiException]s, or unexpected errors. UI error branches call this
  /// instead of hard-casting, so a raw Dio error degrades into the retry
  /// UI instead of crashing the build.
  factory ApiException.from(Object error) {
    if (error is ApiException) return error;
    if (error is DioException) return ApiException.fromDio(error);
    return ApiException(
      'Something went wrong. Please try again.',
      statusCode: 500,
    );
  }

  factory ApiException.fromDio(DioException e) {
    switch (e.type) {
      case DioExceptionType.connectionError:
      case DioExceptionType.connectionTimeout:
      case DioExceptionType.sendTimeout:
      case DioExceptionType.receiveTimeout:
      case DioExceptionType.badCertificate:
        return ApiException(
          'Network error. Please check your connection and try again.',
        );
      case DioExceptionType.badResponse:
        final code = e.response?.statusCode;
        return ApiException(
          extractErrorMessage(e.response?.data, statusCode: code),
          statusCode: code,
          data: e.response?.data,
        );
      case DioExceptionType.cancel:
        return ApiException('Request cancelled.');
      default:
        return ApiException('Something went wrong. Please try again.');
    }
  }

  /// Extracts a human-readable message from DRF error bodies, which come in
  /// several shapes — mirroring `static/js/auth.js` message extraction:
  ///  - `{"detail": "msg"}`
  ///  - `{"error": "msg"}`
  ///  - `{"field": ["msg", ...]}` / `{"non_field_errors": [...]}`
  ///  - a bare string
  static String extractErrorMessage(dynamic data, {int? statusCode}) {
    if (data == null) return _fallback(statusCode);

    // Downloads use ResponseType.bytes, so a DRF JSON error or an nginx/Django
    // error page arrives as raw bytes (List<int>) — decode it, then parse it
    // exactly like an in-memory body.
    if (data is List<int> && data.isNotEmpty) {
      final text = utf8.decode(data, allowMalformed: true).trim();
      if (text.isEmpty) return _fallback(statusCode);
      try {
        final decoded = jsonDecode(text);
        if (decoded is Map || decoded is List) {
          return extractErrorMessage(decoded, statusCode: statusCode);
        }
      } catch (_) {
        // Not JSON — fall through to the string handling below.
      }
      return extractErrorMessage(text, statusCode: statusCode);
    }

    // Django/nginx error pages arrive as HTML markup on 4xx/5xx — don't
    // dump the markup at the user, map it to a readable message instead.
    if (data is String) {
      final text = data.trim();
      if (text.isEmpty) return _fallback(statusCode);
      final lower = text.toLowerCase();
      if (lower.startsWith('<!doctype html') ||
          lower.contains('<html') ||
          bodyContainsErrorPage(text)) {
        return _fallback(statusCode);
      }
      return text;
    }

    if (data is Map) {
      final detail = data['detail'] ?? data['error'];
      if (detail is String && detail.trim().isNotEmpty) return detail.trim();
      if (detail is Map || detail is List) {
        final nested = extractErrorMessage(detail);
        if (nested.isNotEmpty) return nested;
      }
      final nonField = data['non_field_errors'];
      if (nonField is List && nonField.isNotEmpty) {
        return nonField.whereType<String>().join(' ');
      }
      // First field error, e.g. {"email": ["Email or username is required."]}
      for (final value in data.values) {
        if (value is String && value.trim().isNotEmpty) return value.trim();
        if (value is List && value.isNotEmpty) {
          final first = value.first;
          if (first is String && first.trim().isNotEmpty) return first.trim();
        }
      }
    }

    if (data is List && data.isNotEmpty) {
      final first = data.first;
      if (first is String && first.trim().isNotEmpty) return first.trim();
    }

    return _fallback(statusCode);
  }

  static bool bodyContainsErrorPage(String text) {
    return text.contains('Server Error (500)') ||
        text.contains('Internal Server Error') ||
        text.contains('Bad Gateway');
  }

  static String _fallback(int? statusCode) {
    switch (statusCode) {
      case 400:
        return 'Invalid request. Please check the entered details.';
      case 401:
        return 'Session expired. Please login again.';
      case 403:
        return 'You do not have permission to perform this action.';
      case 404:
        return 'The requested resource was not found.';
    }
    if (statusCode == 500) {
      return 'The server couldn\'t save right now (HTTP 500). If a mark '
          'exceeds the exam\'s maximum, lower it or mark the student absent, '
          'then try again.';
    }
    if (statusCode != null && statusCode >= 500) {
      return 'Server error. Please try again later.';
    }
    return 'Something went wrong. Please try again.';
  }

  @override
  String toString() => message;
}
