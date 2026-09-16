import 'dart:async';

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../config.dart';
import '../storage/token_store.dart';
import 'api_exception.dart';
import 'auth_interceptor.dart';

/// Broadcasts a "session expired" event from the auth interceptor
/// (refresh failure) to the auth controller, without creating a
/// circular dependency between the two.
class SessionExpiry {
  SessionExpiry();

  final _controller = StreamController<void>.broadcast();

  Stream<void> get stream => _controller.stream;

  void fire() => _controller.add(null);

  void dispose() => _controller.close();
}

final sessionExpiryProvider = Provider<SessionExpiry>((ref) {
  ref.keepAlive();
  final session = SessionExpiry();
  ref.onDispose(session.dispose);
  return session;
});

final dioProvider = Provider<Dio>((ref) {
  ref.keepAlive();
  final tokens = ref.watch(tokenStoreProvider);
  final session = ref.watch(sessionExpiryProvider);

  final dio = Dio(
    BaseOptions(
      baseUrl: AppConfig.apiBaseUrl,
      connectTimeout: const Duration(seconds: 15),
      receiveTimeout: const Duration(seconds: 30),
      headers: {'Accept': 'application/json'},
      // `cache: 'no-store'` equivalent — never serve cached API responses.
      extra: {'cache': 'no-store'},
    ),
  );

  /// Refresh uses a bare Dio (no auth interceptor) to avoid recursion.
  /// Mirrors `Api.refreshToken()` in `static/js/api.js`: the response
  /// carries only a new `access` (no token rotation) — the original
  /// refresh token is kept.
  Future<String> refresh(String refreshToken) async {
    final bare = Dio(
      BaseOptions(
        baseUrl: AppConfig.apiBaseUrl,
        connectTimeout: const Duration(seconds: 15),
        receiveTimeout: const Duration(seconds: 15),
      ),
    );
    try {
      final response = await bare.post(
        '/auth/token/refresh/',
        data: {'refresh': refreshToken},
      );
      final access = response.data['access'];
      if (access is! String || access.isEmpty) {
        throw ApiException(
          'Session expired. Please login again.',
          statusCode: 401,
        );
      }
      return access;
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    }
  }

  dio.interceptors.add(
    AuthInterceptor(
      tokenStore: tokens,
      refresh: refresh,
      onSessionExpired: session.fire,
    ),
  );

  return dio;
});
