import 'package:dio/dio.dart';

import '../storage/token_store.dart';
import 'api_exception.dart';

/// Replicates the web app's token behavior from `static/js/api.js`:
///
///  - attaches `Authorization: Bearer <access>` to every request;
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
      path.contains('/auth/login/') || path.contains('/auth/token/refresh/');

  @override
  void onRequest(RequestOptions options, RequestInterceptorHandler handler) {
    final token = _tokenStore.accessToken;
    if (token != null) {
      options.headers['Authorization'] = 'Bearer $token';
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
