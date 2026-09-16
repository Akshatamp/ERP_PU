import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_exception.dart';
import '../../../core/network/dio_client.dart';
import '../../../core/storage/token_store.dart';
import '../../../shared/models/user.dart';

/// All auth endpoints live under `/api/auth/` (`accounts/urls.py`).
///
/// Login quirk: the backend's `LoginSerializer` names its identifier
/// field `email`, but accepts the **username or the email** — the app
/// sends the user's input in the `email` field either way.
class AuthRepository {
  AuthRepository(this._dio, this._tokens);

  final Dio _dio;
  final TokenStore _tokens;

  Future<AppUser> login(String identifier, String password) async {
    try {
      final response = await _dio.post(
        '/auth/login/',
        data: {'email': identifier.trim(), 'password': password},
      );
      final data = response.data as Map<String, dynamic>;
      final access = data['access'] as String?;
      final refresh = data['refresh'] as String?;
      final userJson = data['user'];
      if (access == null ||
          refresh == null ||
          userJson is! Map<String, dynamic>) {
        throw ApiException(
          'Login failed. Unexpected server response.',
          statusCode: 500,
        );
      }
      await _tokens.save(access: access, refresh: refresh);
      final user = AppUser.fromJson(userJson);
      await _tokens.saveUser(user);
      return user;
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    }
  }

  /// Restores the session from stored tokens via `GET /auth/me/`
  /// (response: `{user, permissions}`). Call only when tokens exist.
  Future<AppUser> restore() async {
    try {
      final response = await _dio.get('/auth/me/');
      final data = response.data as Map<String, dynamic>;
      final userJson = data['user'];
      if (userJson is! Map<String, dynamic>) {
        throw ApiException('Session restore failed.', statusCode: 500);
      }
      final user = AppUser.fromJson(userJson);
      await _tokens.saveUser(user);
      return user;
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    }
  }

  /// Blacklists the refresh token server-side, then clears local storage.
  /// Server errors are swallowed — a failed remote logout must not trap
  /// the user inside the app (matches `static/js/auth.js` behavior).
  Future<void> logout() async {
    final refresh = _tokens.refreshToken;
    try {
      if (refresh != null) {
        await _dio.post('/auth/logout/', data: {'refresh': refresh});
      }
    } on DioException {
      // Best-effort: token is already cleared below either way.
    } finally {
      await _tokens.clear();
    }
  }

  /// `POST /auth/change-password/` with `{old_password, new_password,
  /// new_password_confirm}`. Throws [ApiException] with the backend's
  /// field message on failure (e.g. "Old password is incorrect.").
  Future<void> changePassword({
    required String oldPassword,
    required String newPassword,
    required String newPasswordConfirm,
  }) async {
    try {
      await _dio.post(
        '/auth/change-password/',
        data: {
          'old_password': oldPassword,
          'new_password': newPassword,
          'new_password_confirm': newPasswordConfirm,
        },
      );
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    }
  }

  /// `PATCH /auth/users/{id}/` with the caller's own `first_name`,
  /// `last_name` and `phone` — mirrors the web profile page
  /// (`static/js/pages/profile.js`). The response uses the slim
  /// `UserUpdateSerializer`, so the session user is refreshed via
  /// `/auth/me/` afterwards.
  Future<void> updateProfile({
    required int userId,
    required String firstName,
    required String lastName,
    required String phone,
  }) async {
    try {
      await _dio.patch(
        '/auth/users/$userId/',
        data: {
          'first_name': firstName.trim(),
          'last_name': lastName.trim(),
          'phone': phone.trim(),
        },
      );
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    }
  }
}

final authRepositoryProvider = Provider<AuthRepository>((ref) {
  ref.keepAlive();
  return AuthRepository(ref.watch(dioProvider), ref.watch(tokenStoreProvider));
});
