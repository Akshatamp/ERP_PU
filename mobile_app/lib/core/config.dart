/// Compile-time configuration for the CampusOS mobile app.
///
/// The API base URL is injected at build/run time:
///
/// ```
/// flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000/api
/// flutter build apk --dart-define=API_BASE_URL=https://campusos.haegl.in/api
/// ```
///
/// The default points at the production backend so a plain release build
/// needs no flags. (The API lives under `campusos.haegl.in` — the bare
/// `haegl.in` host is the company site and 404s every `/api/` path.)
class AppConfig {
  AppConfig._();

  static const appName = 'CampusOS';

  static const apiBaseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'https://campusos.haegl.in/api',
  );

  /// Origin of [apiBaseUrl] (e.g. `https://haegl.in`) — used to make
  /// relative `/media/...` URLs returned by serializers absolute.
  static String get apiOrigin {
    final uri = Uri.parse(apiBaseUrl);
    return '${uri.scheme}://${uri.host}';
  }
}
