import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_exception.dart';
import '../../../core/network/dio_client.dart';
import '../../../core/push/push_service.dart';
import '../../../core/storage/token_store.dart';
import '../data/auth_repository.dart';
import '../../../shared/models/user.dart';

/// Holds the session as `AsyncValue<AppUser?>`:
///  - `AsyncLoading` (no value)  → restoring the session at startup (splash)
///  - `AsyncData(null)`          → logged out
///  - `AsyncData(user)`          → logged in
///
/// The router watches this provider and redirects accordingly.
class AuthController extends AsyncNotifier<AppUser?> {
  @override
  Future<AppUser?> build() {
    ref.keepAlive();
    final tokens = ref.watch(tokenStoreProvider);

    // Refresh failure mid-session (auth interceptor) → drop to login.
    final sub = ref.watch(sessionExpiryProvider).stream.listen((_) {
      if (state.value != null) state = const AsyncData(null);
    });
    ref.onDispose(sub.cancel);

    return _restore(tokens);
  }

  Future<AppUser?> _restore(TokenStore tokens) async {
    await tokens.load();
    if (!tokens.hasTokens) return null;
    try {
      final user = await ref.read(authRepositoryProvider).restore();
      // Re-register push for the resumed session (no-op w/o FCM config).
      unawaited(ref.read(pushServiceProvider).onLoggedIn());
      return user;
    } on ApiException catch (e) {
      if (e.isNetworkError) {
        // Offline at startup: keep the cached identity (identity only —
        // no data caching), matching the web app's localStorage user.
        return await tokens.readCachedUser();
      }
      // 401-after-refresh: interceptor already cleared the tokens.
      return null;
    }
  }

  /// Throws [ApiException] on failure — the login screen renders it.
  /// On success the state change makes the router navigate to the
  /// role home automatically.
  Future<void> login(String identifier, String password) async {
    // Any stored tokens belong to an older session/server. Clear them before
    // POSTing — a stale Bearer header would otherwise make the backend's JWT
    // authenticator 401 the whole login with "Given token not valid for any
    // token type" before the credentials are even checked.
    await ref.read(tokenStoreProvider).clear();
    final user = await ref
        .read(authRepositoryProvider)
        .login(identifier, password);
    state = AsyncData(user);
    // Fire-and-forget: register this device for push (no-op when FCM is
    // not configured).
    unawaited(ref.read(pushServiceProvider).onLoggedIn());
  }

  Future<void> logout() async {
    await ref.read(pushServiceProvider).onLoggedOut();
    await ref.read(authRepositoryProvider).logout();
    state = const AsyncData(null);
  }

  /// Re-fetches `/auth/me/` and updates the session user — lets a user
  /// parked on the no-student-profile screen recover as soon as the
  /// administration links their profile. Throws [ApiException] on
  /// failure (caller renders it).
  Future<void> refreshUser() async {
    final user = await ref.read(authRepositoryProvider).restore();
    state = AsyncData(user);
  }

  /// PATCHes the caller's own name/phone (`/auth/users/{id}/`) and then
  /// reloads the session user from `/auth/me/`. Throws [ApiException] on
  /// failure (caller renders it).
  Future<void> updateProfile({
    required String firstName,
    required String lastName,
    required String phone,
  }) async {
    final current = state.value;
    if (current == null) {
      throw ApiException('Not signed in.', statusCode: 401);
    }
    await ref
        .read(authRepositoryProvider)
        .updateProfile(
          userId: current.id,
          firstName: firstName,
          lastName: lastName,
          phone: phone,
        );
    final user = await ref.read(authRepositoryProvider).restore();
    state = AsyncData(user);
  }
}

final authControllerProvider = AsyncNotifierProvider<AuthController, AppUser?>(
  AuthController.new,
);

/// Current user (null when logged out) — convenience for feature code
/// that needs section/AY ids without watching the full async controller.
final authUserProvider = Provider<AppUser?>(
  (ref) => ref.watch(authControllerProvider).value,
);
