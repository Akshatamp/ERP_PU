import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../features/auth/presentation/auth_controller.dart';
import '../shared/models/user.dart';
import 'app_theme.dart';

/// Accent colour pinned app-wide (both roles): the website's blue/teal/cyan
/// brand trio. Not user-selectable — there is no appearance screen.
AppColorTheme accentForRole(AppRole? role) => AppColorTheme.blue;

/// Active accent colour theme, derived from the logged-in user's role. The
/// theme rebuilds automatically on login/logout/role change.
final accentThemeProvider = Provider<AppColorTheme>((ref) {
  return accentForRole(ref.watch(authUserProvider)?.role);
});

/// Always follow the OS light/dark setting.
final themeModeProvider = Provider<ThemeMode>((ref) => ThemeMode.system);