import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:campusos/features/auth/presentation/auth_controller.dart';
import 'package:campusos/shared/models/user.dart';
import 'package:campusos/theme/app_theme.dart';
import 'package:campusos/theme/theme_controller.dart';

void main() {
  group('AppColorTheme', () {
    test('has 7 distinct accent palettes', () {
      expect(AppColorTheme.values.length, 7);
      final ids = AppColorTheme.values.map((t) => t.id).toSet();
      expect(ids.length, 7, reason: 'ids must be unique (storage keys)');
    });

    test('fromId round-trips and falls back to blue', () {
      for (final t in AppColorTheme.values) {
        expect(AppColorTheme.fromId(t.id), t);
      }
      expect(AppColorTheme.fromId('nope'), AppColorTheme.blue);
      expect(AppColorTheme.fromId(null), AppColorTheme.blue);
    });
  });

  group('AppTheme light/dark', () {
    for (final t in AppColorTheme.values) {
      test('${t.label} light keeps primary and light-gradients', () {
        final theme = AppTheme.light(t);
        expect(theme.brightness, Brightness.light);
        expect(theme.colorScheme.primary, t.primary);
        final ac = theme.extension<AppThemeColors>()!;
        expect(ac.primaryGradient, [t.primary, t.accent, t.accentEnd]);
        expect(ac.accentGradient, [t.accent, t.accentEnd]);
      });

      test('${t.label} dark is dark, brightened, and dark-gradients', () {
        final theme = AppTheme.dark(t);
        expect(theme.brightness, Brightness.dark);
        expect(theme.colorScheme.primary, t.darkPrimary);
        final ac = theme.extension<AppThemeColors>()!;
        expect(ac.primaryGradient, [t.darkPrimary, t.darkAccent, t.darkAccentEnd]);
        expect(ac.accentGradient, [t.darkAccent, t.darkAccentEnd]);
      });
    }
  });

  group('Brand accent (both roles)', () {
    AppUser user(String roleName) => AppUser(id: 1, roleName: roleName);

    ProviderContainer makeContainer(AppUser? loggedIn) {
      final container = ProviderContainer(
        overrides: [authUserProvider.overrideWithValue(loggedIn)],
      );
      addTearDown(container.dispose);
      return container;
    }

    test('no user (logged out / restoring) defaults to blue', () {
      expect(makeContainer(null).read(accentThemeProvider), AppColorTheme.blue);
    });

    test('student role uses blue', () {
      expect(
        makeContainer(user('Student')).read(accentThemeProvider),
        AppColorTheme.blue,
      );
    });

    test('faculty role uses blue too (same brand)', () {
      expect(
        makeContainer(user('Faculty')).read(accentThemeProvider),
        AppColorTheme.blue,
      );
    });

    test('lecturer role uses blue too', () {
      expect(
        makeContainer(user('Lecturer')).read(accentThemeProvider),
        AppColorTheme.blue,
      );
    });

    test('neutral/other roles fall back to blue', () {
      for (final role in ['Head of Department', 'Admin', 'Principal', '']) {
        expect(
          makeContainer(user(role)).read(accentThemeProvider),
          AppColorTheme.blue,
          reason: 'role "$role" should fall back to blue',
        );
      }
    });

    test('themeModeProvider follows the system setting', () {
      expect(makeContainer(null).read(themeModeProvider), ThemeMode.system);
    });
  });
}