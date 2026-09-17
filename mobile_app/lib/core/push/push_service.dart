import 'dart:async';
import 'dart:io' show Platform;

import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../features/notifications/data/notification_repository.dart';
import '../network/api_exception.dart';

/// FCM push wiring for the app.
///
/// Firebase options are injected at build time via `--dart-define`s, so
/// the app builds and runs fine without a `google-services.json` (push
/// simply stays off) — drop in the JSON + defines when the Firebase
/// project is created (README → "Enable push").
///
/// Options (all required to arm push):
/// `FIREBASE_API_KEY`, `FIREBASE_APP_ID`, `FIREBASE_SENDER_ID`,
/// `FIREBASE_PROJECT_ID`.
class PushService {
  PushService(this._ref);

  final Ref _ref;
  StreamSubscription? _tapSub;
  FlutterLocalNotificationsPlugin? _plugin;
  bool _localNotificationsReady = false;
  final _taps = StreamController<String>.broadcast();

  /// Emits when a push is tapped (foreground/background/terminated).
  Stream<String> get taps => _taps.stream;

  bool get _enabled =>
      const String.fromEnvironment('FIREBASE_API_KEY') != '' &&
      const String.fromEnvironment('FIREBASE_APP_ID') != '' &&
      const String.fromEnvironment('FIREBASE_SENDER_ID') != '' &&
      const String.fromEnvironment('FIREBASE_PROJECT_ID') != '';

  /// Arms FCM (idempotent). No-ops when Firebase options are absent.
  Future<void> init() async {
    if (!_enabled) return;
    try {
      await Firebase.initializeApp(
        options: const FirebaseOptions(
          apiKey: String.fromEnvironment('FIREBASE_API_KEY'),
          appId: String.fromEnvironment('FIREBASE_APP_ID'),
          messagingSenderId: String.fromEnvironment('FIREBASE_SENDER_ID'),
          projectId: String.fromEnvironment('FIREBASE_PROJECT_ID'),
        ),
      );
    } on FirebaseException {
      // Already initialized (hot restart) — fine.
    } catch (_) {
      return; // Push stays off if Firebase cannot start.
    }
    await FirebaseMessaging.instance.setAutoInitEnabled(true);

    // Foreground: show a heads-up local notification.
    await _localNotifications();
    FirebaseMessaging.onMessage.listen(_showForeground);

    // Tap handling (background/terminated + foreground taps via local
    // notification payload).
    FirebaseMessaging.onMessageOpenedApp.listen(
      (m) => _taps.add(m.data['notification_id']?.toString() ?? ''),
    );
    final initial = await FirebaseMessaging.instance.getInitialMessage();
    if (initial != null) {
      _taps.add(initial.data['notification_id']?.toString() ?? '');
    }
    _tapSub = FirebaseMessaging.instance.onTokenRefresh.listen((_) {
      onLoggedIn(); // Re-register the (possibly rotated) token.
    });
  }

  /// Requests permission and registers the device for the logged-in user.
  /// Call after login/restore; no-op when push is disabled.
  Future<void> onLoggedIn() async {
    if (!_enabled) return;
    try {
      await FirebaseMessaging.instance.requestPermission();
      final token = await FirebaseMessaging.instance.getToken();
      if (token == null || token.isEmpty) return;
      await _ref
          .read(notificationRepositoryProvider)
          .registerDevice(
            token: token,
            platform: Platform.isIOS ? 'ios' : 'android',
          );
    } on ApiException catch (e) {
      if (e.isNetworkError) return; // Offline — retry on next login/start.
      rethrow;
    }
  }

  /// Deactivates the device token (logout). Best-effort.
  Future<void> onLoggedOut() async {
    if (!_enabled) return;
    try {
      final token = await FirebaseMessaging.instance.getToken();
      if (token != null) {
        await _ref.read(notificationRepositoryProvider).unregisterDevice(token);
      }
    } catch (_) {
      // Best-effort — never block logout.
    }
  }

  void dispose() => _tapSub?.cancel();

  /// Local heads-up notifications for messages received in foreground.
  Future<void> _localNotifications() async {
    if (_localNotificationsReady) return;
    _localNotificationsReady = true;
    const android = AndroidInitializationSettings('@mipmap/ic_launcher');
    const settings = InitializationSettings(android: android);
    final plugin = FlutterLocalNotificationsPlugin();
    await plugin.initialize(
      settings: settings,
      onDidReceiveNotificationResponse: (resp) {
        _taps.add(resp.payload ?? '');
      },
    );
    _plugin = plugin;
  }

  Future<void> _showForeground(RemoteMessage m) async {
    final plugin = _plugin;
    if (plugin == null) return;
    await plugin.show(
      id: m.messageId?.hashCode ?? DateTime.now().millisecondsSinceEpoch,
      title: m.notification?.title ?? 'CampusOS',
      body: m.notification?.body ?? m.data['body']?.toString() ?? '',
      notificationDetails: NotificationDetails(
        android: AndroidNotificationDetails(
          'campusos_default',
          'General',
          channelDescription: 'CampusOS announcements and alerts',
          importance: Importance.max,
          priority: Priority.high,
          styleInformation: BigTextStyleInformation(''),
        ),
      ),
      payload: m.data['notification_id']?.toString() ?? '',
    );
  }
}

final pushServiceProvider = Provider<PushService>((ref) {
  final svc = PushService(ref);
  ref.onDispose(svc.dispose);
  return svc;
});
