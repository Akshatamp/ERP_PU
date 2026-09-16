import 'dart:async';

import 'package:connectivity_plus/connectivity_plus.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'core/push/push_service.dart';
import 'features/auth/presentation/auth_controller.dart';
import 'routing/app_router.dart';
import 'theme/app_theme.dart';
import 'theme/theme_controller.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  final container = ProviderContainer();
  runApp(
    UncontrolledProviderScope(container: container, child: const CampusOSApp()),
  );
}

class CampusOSApp extends ConsumerStatefulWidget {
  const CampusOSApp({super.key});

  @override
  ConsumerState<CampusOSApp> createState() => _CampusOSAppState();
}

class _CampusOSAppState extends ConsumerState<CampusOSApp> {
  /// Root messenger so the offline banner shows above every screen and
  /// navigation branch.
  final _messengerKey = GlobalKey<ScaffoldMessengerState>();

  StreamSubscription? _tapSub;
  StreamSubscription<List<ConnectivityResult>>? _connectivitySub;
  bool _offlineBannerShowing = false;

  @override
  void initState() {
    super.initState();
    // Push is a no-op unless Firebase dart-defines are provided.
    final push = ref.read(pushServiceProvider);
    push.init();
    _tapSub = push.taps.listen((_) => _openNotifications());
    // Global offline banner (plan: online-first with friendly offline state).
    _connectivitySub = Connectivity().onConnectivityChanged.listen(
      _onConnectivityChanged,
    );
  }

  void _onConnectivityChanged(List<ConnectivityResult> results) {
    final offline =
        results.isEmpty || results.every((r) => r == ConnectivityResult.none);
    final messenger = _messengerKey.currentState;
    if (messenger == null) return;
    if (offline && !_offlineBannerShowing) {
      _offlineBannerShowing = true;
      messenger.showMaterialBanner(
        MaterialBanner(
          leading: const Icon(Icons.wifi_off_outlined),
          content: const Text(
            'You are offline. Check your connection and try again.',
          ),
          actions: [
            TextButton(
              onPressed: messenger.clearMaterialBanners,
              child: const Text('Dismiss'),
            ),
          ],
        ),
      );
    } else if (!offline && _offlineBannerShowing) {
      _offlineBannerShowing = false;
      messenger.clearMaterialBanners();
    }
  }

  void _openNotifications() {
    final user = ref.read(authUserProvider);
    if (user == null) return;
    ref
        .read(appRouterProvider)
        .go(
          user.isStudent ? '/student/notifications' : '/faculty/notifications',
        );
  }

  @override
  void dispose() {
    _tapSub?.cancel();
    _connectivitySub?.cancel();
    super.dispose();
  }


  @override
  Widget build(BuildContext context) {
    final router = ref.read(appRouterProvider);
    final accent = ref.watch(accentThemeProvider);
    final themeMode = ref.watch(themeModeProvider);
    return MaterialApp.router(
      title: 'CampusOS',
      theme: AppTheme.light(accent),
      darkTheme: AppTheme.dark(accent),
      themeMode: themeMode,
      routerConfig: router,
      scaffoldMessengerKey: _messengerKey,
      debugShowCheckedModeBanner: false,
    );
  }
}
