import 'dart:convert';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

import '../../shared/models/user.dart';

/// Stores JWT tokens and the cached user profile in secure storage
/// (Android Keystore / iOS Keychain), mirroring the web app's
/// `localStorage` usage in `static/js/api.js`.
///
/// Tokens are cached in memory after the first read so the auth
/// interceptor can attach them to every request without awaiting I/O.
class TokenStore {
  TokenStore(this._storage);

  static const _kAccess = 'access_token';
  static const _kRefresh = 'refresh_token';
  static const _kUser = 'user_json';

  final FlutterSecureStorage _storage;

  String? _access;
  String? _refresh;
  AppUser? _cachedUser;
  bool _loaded = false;

  String? get accessToken => _access;
  String? get refreshToken => _refresh;

  bool get hasTokens => _access != null || _refresh != null;

  /// Loads tokens (and the cached user) from secure storage once.
  Future<void> _ensureLoaded() async {
    if (_loaded) return;
    _access = await _storage.read(key: _kAccess);
    _refresh = await _storage.read(key: _kRefresh);
    final userJson = await _storage.read(key: _kUser);
    if (userJson != null) {
      try {
        _cachedUser = AppUser.fromJson(
          jsonDecode(userJson) as Map<String, dynamic>,
        );
      } catch (_) {
        // Corrupted cache — ignore, restore() will re-fetch from /auth/me/.
      }
    }
    _loaded = true;
  }

  /// Must be awaited once at startup (auth controller restore) before
  /// [hasTokens] is meaningful.
  Future<void> load() => _ensureLoaded();

  Future<void> save({required String access, required String refresh}) async {
    _access = access;
    _refresh = refresh;
    await _storage.write(key: _kAccess, value: access);
    await _storage.write(key: _kRefresh, value: refresh);
  }

  /// Persists a rotated access token (refresh flow).
  Future<void> updateAccess(String access) async {
    _access = access;
    await _storage.write(key: _kAccess, value: access);
  }

  Future<void> saveUser(AppUser user) async {
    _cachedUser = user;
    await _storage.write(key: _kUser, value: jsonEncode(user.toJson()));
  }

  /// Last known user, usable offline. Returns null when nothing is cached.
  AppUser? get cachedUser => _cachedUser;

  Future<AppUser?> readCachedUser() async {
    await _ensureLoaded();
    return _cachedUser;
  }

  Future<void> clear() async {
    _access = null;
    _refresh = null;
    _cachedUser = null;
    await _storage.deleteAll();
  }
}

final tokenStoreProvider = Provider<TokenStore>((ref) {
  ref.keepAlive();
  return TokenStore(const FlutterSecureStorage());
});
