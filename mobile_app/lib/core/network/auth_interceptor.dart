import 'package:dio/dio.dart';

import '../storage/token_store.dart';
import 'api_exception.dart';

/// Replicates the web app's token behavior from `static/js/api.js`:
///
///  - attaches `Authorization: Bearer <access>` to every request EXCEPT the
///    auth endpoints themselves — a stale leftover token on `/auth/login/`
///    would otherwise make the backend's JWT authenticator 401 the whole
///    request (`detail: Given token not valid for any token type`) before
///    credentials are even checked;
///  - on 401 (except login/refresh endpoints) refreshes the access token
///    once (single-flight, queued) and replays the failed request;
///  - on refresh failure clears the session and fires [onSessionExpired]
///    so the router sends the user back to the login screen.
class AuthInterceptor extends Interceptor {
  AuthInterceptor({
    required TokenStore tokenStore,
    required Future<String> Function(String refreshToken) refresh,
    required void Function() onSessionExpired,
  }) : _tokenStore = tokenStore,
       _refresh = refresh,
       _onSessionExpired = onSessionExpired;

  final TokenStore _tokenStore;
  final Future<String> Function(String refreshToken) _refresh;
  final void Function() _onSessionExpired;

  /// Single-flight lock so concurrent 401s share one refresh call.
  Future<String>? _refreshing;

  bool _isAuthPath(String path) =>
      path.contains('/auth/login/') ||
      path.contains('/auth/logout/') ||
      path.contains('/auth/token/refresh/');

  @override
  void onRequest(RequestOptions options, RequestInterceptorHandler handler) {
    if (!_isAuthPath(options.path)) {
      final token = _tokenStore.accessToken;
      if (token != null) {
        options.headers['Authorization'] = 'Bearer $token';
      }
    }
    handler.next(options);
  }

  @override
  void onError(DioException err, ErrorInterceptorHandler handler) async {
    final requestOptions = err.requestOptions;
    final is401 = err.response?.statusCode == 401;

    if (!is401 ||
        _isAuthPath(requestOptions.path) ||
        _tokenStore.refreshToken == null) {
      handler.next(err);
      return;
    }

    // FormData bodies cannot be replayed (the multipart stream is consumed).
    // Upload flows must ensure token freshness before starting; when an
    // upload does expire mid-flight the user is asked to retry.
    if (requestOptions.data is FormData) {
      handler.next(err);
      return;
    }

    try {
      final access = await _refreshAccess();
      requestOptions.headers['Authorization'] = 'Bearer $access';
      // A bare Dio instance fetches the replay — the original request already
      // passed through this interceptor and must not be re-intercepted.
      final response = await Dio().fetch(requestOptions);
      handler.resolve(response);
    } on ApiException {
      // Refresh failed (invalid/blacklisted/foreign refresh token) — the
      // stored session is unusable.
      await _tokenStore.clear();
      _onSessionExpired();
      handler.next(err);
    } on DioException catch (replayErr) {
      // The replayed request failed again. Only a completing HTTP response
      // means the fresh access token is still rejected (e.g. it was signed by
      // a different server's key) — clear the session. Connection-level
      // failures pass through as the original error so a flaky network does
      // not log the user out.
      if (replayErr.response == null) {
        handler.next(err);
        return;
      }
      await _tokenStore.clear();
      _onSessionExpired();
      handler.next(err);
    }
  }

  Future<String> _refreshAccess() {
    return _refreshing ??= () async {
      try {
        final refresh = _tokenStore.refreshToken!;
        final access = await _refresh(refresh);
        await _tokenStore.updateAccess(access);
        return access;
      } finally {
        _refreshing = null;
      }
    }();
  }
}
