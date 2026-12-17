import 'package:flutter/material.dart';

/// One selectable accent colour theme. Every palette ships a tuned light and
/// dark scheme ([AppTheme.light]/[AppTheme.dark]) plus per-accent gradients so
/// hero/header surfaces follow the chosen hue.
enum AppColorTheme {
  blue(
    id: 'blue',
    label: 'Blue',
    seed: Color(0xFF2563EB),
    primary: Color(0xFF2563EB),
    primaryDark: Color(0xFF1D4ED8),
    primaryLight: Color(0xFF60A5FA),
    accent: Color(0xFF14B8A6),
    accentEnd: Color(0xFF06B6D4),
    darkPrimary: Color(0xFF3B82F6),
    darkPrimaryDark: Color(0xFF2563EB),
    darkPrimaryLight: Color(0xFF60A5FA),
    darkAccent: Color(0xFF2DD4BF),
    darkAccentEnd: Color(0xFF22D3EE),
  ),
  indigo(
    id: 'indigo',
    label: 'Indigo',
    seed: Color(0xFF6366F1),
    primary: Color(0xFF6366F1),
    primaryDark: Color(0xFF4338CA),
    primaryLight: Color(0xFF818CF8),
    accent: Color(0xFF8B5CF6),
    accentEnd: Color(0xFFA855F7),
    darkPrimary: Color(0xFF818CF8),
    darkPrimaryDark: Color(0xFF6366F1),
    darkPrimaryLight: Color(0xFFA5B4FC),
    darkAccent: Color(0xFFA78BFA),
    darkAccentEnd: Color(0xFFC084FC),
  ),
  emerald(
    id: 'emerald',
    label: 'Green',
    seed: Color(0xFF10B981),
    primary: Color(0xFF10B981),
    primaryDark: Color(0xFF047857),
    primaryLight: Color(0xFF34D399),
    accent: Color(0xFF14B8A6),
    accentEnd: Color(0xFF0EA5E9),
    darkPrimary: Color(0xFF34D399),
    darkPrimaryDark: Color(0xFF059669),
    darkPrimaryLight: Color(0xFF6EE7B7),
    darkAccent: Color(0xFF2DD4BF),
    darkAccentEnd: Color(0xFF38BDF8),
  ),
  teal(
    id: 'teal',
    label: 'Teal',
    seed: Color(0xFF0EA5E9),
    primary: Color(0xFF0EA5E9),
    primaryDark: Color(0xFF0369A1),
    primaryLight: Color(0xFF38BDF8),
    accent: Color(0xFF06B6D4),
    accentEnd: Color(0xFF0D9488),
    darkPrimary: Color(0xFF38BDF8),
    darkPrimaryDark: Color(0xFF0284C7),
    darkPrimaryLight: Color(0xFF7DD3FC),
    darkAccent: Color(0xFF22D3EE),
    darkAccentEnd: Color(0xFF2DD4BF),
  ),
  amber(
    id: 'amber',
    label: 'Amber',
    seed: Color(0xFFF59E0B),
    primary: Color(0xFFD97706),
    primaryDark: Color(0xFF92400E),
    primaryLight: Color(0xFFFBBF24),
    accent: Color(0xFFF97316),
    accentEnd: Color(0xFFEF4444),
    darkPrimary: Color(0xFFFBBF24),
    darkPrimaryDark: Color(0xFFF59E0B),
    darkPrimaryLight: Color(0xFFFCD34D),
    darkAccent: Color(0xFFFB923C),
    darkAccentEnd: Color(0xFFF87171),
  ),
  rose(
    id: 'rose',
    label: 'Rose',
    seed: Color(0xFFF43F5E),
    primary: Color(0xFFE11D48),
    primaryDark: Color(0xFF9F1239),
    primaryLight: Color(0xFFFB7185),
    accent: Color(0xFFEC4899),
    accentEnd: Color(0xFFF43F5E),
    darkPrimary: Color(0xFFFB7185),
    darkPrimaryDark: Color(0xFFF43F5E),
    darkPrimaryLight: Color(0xFFFDA4AF),
    darkAccent: Color(0xFFF472B6),
    darkAccentEnd: Color(0xFFFB7185),
  ),
  purple(
    id: 'purple',
    label: 'Purple',
    seed: Color(0xFF8B5CF6),
    primary: Color(0xFF8B5CF6),
    primaryDark: Color(0xFF6D28D9),
    primaryLight: Color(0xFFA78BFA),
    accent: Color(0xFFA855F7),
    accentEnd: Color(0xFFEC4899),
    darkPrimary: Color(0xFFA78BFA),
    darkPrimaryDark: Color(0xFF8B5CF6),
    darkPrimaryLight: Color(0xFFC4B5FD),
    darkAccent: Color(0xFFC084FC),
    darkAccentEnd: Color(0xFFF472B6),
  );

  const AppColorTheme({
    required this.id,
    required this.label,
    required this.seed,
    required this.primary,
    required this.primaryDark,
    required this.primaryLight,
    required this.accent,
    required this.accentEnd,
    required this.darkPrimary,
    required this.darkPrimaryDark,
    required this.darkPrimaryLight,
    required this.darkAccent,
    required this.darkAccentEnd,
  });

  /// Stable storage key (never localise/reorder the ids).
  final String id;
  final String label;

  // Light-mode accent.
  final Color seed;
  final Color primary;
  final Color primaryDark;
  final Color primaryLight;
  final Color accent;

  /// Second stop of [AppThemeColors.light().accentGradient].
  final Color accentEnd;

  // Dark-mode accent (brightened so saturated dark surfaces stay legible).
  final Color darkPrimary;
  final Color darkPrimaryDark;
  final Color darkPrimaryLight;
  final Color darkAccent;
  final Color darkAccentEnd;

  static AppColorTheme fromId(String? id) {
    return AppColorTheme.values.firstWhere(
      (t) => t.id == id,
      orElse: () => AppColorTheme.blue,
    );
  }
}

/// Material 3 theme factory for CampusOS — matched to the web design system
/// (`static/css/style.css`) but accent-driven: the [AppColorTheme] supplied
/// seeds the whole color scheme while buttons, chips, the navigation bar and
/// form fields keep one shared, consistent treatment.
class AppTheme {
  AppTheme._();

  /// Web page ground (`--light`).
  static const Color _ground = Color(0xFFF7F9FC);

  static ThemeData light(AppColorTheme t) {
    final ColorScheme scheme = ColorScheme.fromSeed(
      seedColor: t.seed,
      primary: t.primary,
    );
    return _base(_withAccent(scheme, t), t);
  }

  static ThemeData dark(AppColorTheme t) {
    final ColorScheme scheme = ColorScheme.fromSeed(
      seedColor: t.seed,
      brightness: Brightness.dark,
      primary: t.darkPrimary,
    );
    return _base(_withAccent(scheme, t), t);
  }

  /// Layers the palette's second/third brand colours onto the seed-derived
  /// scheme so teal (secondary) and cyan (tertiary) flow through the whole
  /// Material system alongside the blue primary.
  static ColorScheme _withAccent(ColorScheme scheme, AppColorTheme t) {
    final isDark = scheme.brightness == Brightness.dark;
    final secondary = isDark ? t.darkAccent : t.accent;
    final tertiary = isDark ? t.darkAccentEnd : t.accentEnd;
    return scheme.copyWith(
      secondary: secondary,
      onSecondary: isDark ? const Color(0xFF00332D) : Colors.white,
      secondaryContainer: secondary.withValues(alpha: isDark ? 0.22 : 0.16),
      onSecondaryContainer: isDark
          ? const Color(0xFFBFF5EC)
          : const Color(0xFF064A44),
      tertiary: tertiary,
      onTertiary: isDark ? const Color(0xFF00333E) : Colors.white,
      tertiaryContainer: tertiary.withValues(alpha: isDark ? 0.22 : 0.16),
      onTertiaryContainer: isDark
          ? const Color(0xFFBEF3FC)
          : const Color(0xFF05495A),
    );
  }

  static ThemeData _base(ColorScheme scheme, AppColorTheme t) {
    final bool isDark = scheme.brightness == Brightness.dark;
    final Color cardColor = isDark ? const Color(0xFF1A2029) : Colors.white;
    return ThemeData(
      useMaterial3: true,
      colorScheme: scheme,
      extensions: [
        AppThemeColors.of(t, brightness: scheme.brightness),
      ],
      scaffoldBackgroundColor: isDark ? const Color(0xFF101418) : _ground,
      appBarTheme: AppBarTheme(
        centerTitle: false,
        elevation: 0,
        scrolledUnderElevation: 0,
        backgroundColor: isDark ? const Color(0xFF161C24) : Colors.white,
        surfaceTintColor: Colors.transparent,
        titleTextStyle: TextStyle(
          color: scheme.onSurface,
          fontSize: 17,
          fontWeight: FontWeight.w700,
        ),
      ),
      cardTheme: CardThemeData(
        elevation: 0,
        color: cardColor,
        margin: const EdgeInsets.all(4),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(14),
          side: BorderSide(color: scheme.outlineVariant.withValues(alpha: 0.6)),
        ),
      ),
      chipTheme: ChipThemeData(
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(8),
          side: BorderSide(color: scheme.outlineVariant),
        ),
        labelStyle: TextStyle(
          fontSize: 12.5,
          fontWeight: FontWeight.w600,
          color: scheme.onSurfaceVariant,
        ),
        selectedColor: scheme.secondaryContainer,
        showCheckmark: false,
      ),
      navigationBarTheme: NavigationBarThemeData(
        height: 68,
        indicatorColor: scheme.secondaryContainer,
        backgroundColor: isDark ? const Color(0xFF161C24) : Colors.white,
        surfaceTintColor: Colors.transparent,
        indicatorShape: const RoundedRectangleBorder(
          borderRadius: BorderRadius.all(Radius.circular(10)),
        ),
        iconTheme: WidgetStateProperty.resolveWith(
          (states) => IconThemeData(
            size: 24,
            color: states.contains(WidgetState.selected)
                ? scheme.onSecondaryContainer
                : scheme.onSurfaceVariant,
          ),
        ),
        labelTextStyle: WidgetStateProperty.resolveWith(
          (states) {
            final selected = states.contains(WidgetState.selected);
            return TextStyle(
              fontSize: 11.5,
              height: 1.1,
              fontWeight: selected ? FontWeight.w700 : FontWeight.w500,
              color: selected ? scheme.onSurface : scheme.onSurfaceVariant,
            );
          },
        ),
        labelBehavior: NavigationDestinationLabelBehavior.alwaysShow,
      ),
      inputDecorationTheme: InputDecorationThemeData(
        filled: true,
        fillColor: isDark ? const Color(0xFF1A2029) : Colors.white,
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: BorderSide(color: scheme.outlineVariant),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: BorderSide(color: scheme.outlineVariant),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: BorderSide(color: scheme.primary, width: 1.6),
        ),
        errorBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: BorderSide(color: scheme.error, width: 1.4),
        ),
        focusedErrorBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: BorderSide(color: scheme.error, width: 1.6),
        ),
        contentPadding: const EdgeInsets.symmetric(
          horizontal: 14,
          vertical: 14,
        ),
      ),
      filledButtonTheme: FilledButtonThemeData(
        style: FilledButton.styleFrom(
          backgroundColor: scheme.primary,
          foregroundColor: scheme.onPrimary,
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(12),
          ),
          minimumSize: const Size(0, 46),
          textStyle: const TextStyle(
            fontSize: 14.5,
            fontWeight: FontWeight.w700,
          ),
        ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          foregroundColor: scheme.primary,
          side: BorderSide(color: scheme.outlineVariant),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(12),
          ),
          minimumSize: const Size(0, 44),
          textStyle: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600),
        ),
      ),
      textButtonTheme: TextButtonThemeData(
        style: TextButton.styleFrom(
          foregroundColor: scheme.primary,
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(12),
          ),
          textStyle: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600),
        ),
      ),
      iconButtonTheme: IconButtonThemeData(
        style: IconButton.styleFrom(
          shape: const CircleBorder(),
          visualDensity: VisualDensity.standard,
        ),
      ),
      popupMenuTheme: PopupMenuThemeData(
        color: cardColor,
        surfaceTintColor: Colors.transparent,
        elevation: 2,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(14),
          side: BorderSide(color: scheme.outlineVariant.withValues(alpha: 0.5)),
        ),
      ),
      tabBarTheme: TabBarThemeData(
        labelColor: scheme.primary,
        unselectedLabelColor: scheme.onSurfaceVariant,
        indicatorColor: scheme.primary,
        dividerColor: scheme.outlineVariant.withValues(alpha: 0.5),
        labelStyle: const TextStyle(fontWeight: FontWeight.w700),
        unselectedLabelStyle: const TextStyle(fontWeight: FontWeight.w600),
      ),
      segmentedButtonTheme: SegmentedButtonThemeData(
        style: SegmentedButton.styleFrom(
          selectedForegroundColor: scheme.primary,
          selectedBackgroundColor: scheme.secondaryContainer.withValues(
            alpha: 0.55,
          ),
          side: BorderSide(color: scheme.outlineVariant),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(10),
          ),
          textStyle: const TextStyle(
            fontSize: 13,
            fontWeight: FontWeight.w600,
          ),
          visualDensity: VisualDensity.compact,
        ),
      ),
      switchTheme: SwitchThemeData(
        thumbColor: WidgetStateProperty.resolveWith(
          (states) =>
              states.contains(WidgetState.selected) ? scheme.primary : null,
        ),
        trackColor: WidgetStateProperty.resolveWith(
          (states) => states.contains(WidgetState.selected)
              ? scheme.primary.withValues(alpha: 0.5)
              : null,
        ),
      ),
      checkboxTheme: CheckboxThemeData(
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(4)),
        side: BorderSide(color: scheme.outlineVariant),
        fillColor: WidgetStateProperty.resolveWith(
          (states) =>
              states.contains(WidgetState.selected) ? scheme.primary : null,
        ),
      ),
      snackBarTheme: SnackBarThemeData(
        behavior: SnackBarBehavior.floating,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
      ),
      dividerTheme: DividerThemeData(
        color: scheme.outlineVariant.withValues(alpha: 0.5),
        space: 1,
        thickness: 1,
      ),
      pageTransitionsTheme: const PageTransitionsTheme(
        builders: {
          TargetPlatform.android: FadeForwardsPageTransitionsBuilder(),
          TargetPlatform.iOS: FadeForwardsPageTransitionsBuilder(),
          TargetPlatform.windows: FadeForwardsPageTransitionsBuilder(),
          TargetPlatform.macOS: FadeForwardsPageTransitionsBuilder(),
          TargetPlatform.linux: FadeForwardsPageTransitionsBuilder(),
        },
      ),
      // Explicit colors: ListTile treats a provided style as a full
      // replacement, so a colorless TextStyle here renders invisible text.
      listTileTheme: ListTileThemeData(
        dense: false,
        titleTextStyle: TextStyle(
          fontSize: 14.5,
          fontWeight: FontWeight.w600,
          color: scheme.onSurface,
        ),
        subtitleTextStyle: TextStyle(
          fontSize: 12.5,
          color: scheme.onSurfaceVariant,
        ),
      ),
      progressIndicatorTheme: ProgressIndicatorThemeData(
        color: scheme.tertiary,
        linearTrackColor: scheme.surfaceContainerHighest,
      ),
    );
  }
}

/// Semantic palette exposed through the theme
/// (`Theme.of(context).extension<AppThemeColors>()` or `context.appColors`).
/// Mirrors the web design system's status colors so every state
/// (paid/pending/failed, present/absent/late, pass/fail) speaks the same
/// color across the app. Gradients follow the active [AppColorTheme].
class AppThemeColors extends ThemeExtension<AppThemeColors> {
  const AppThemeColors({
    required this.success,
    required this.warning,
    required this.danger,
    required this.info,
    required this.onSuccess,
    required this.onWarning,
    required this.onDanger,
    required this.onInfo,
    required this.primaryGradient,
    required this.accentGradient,
  });

  /// Positive states: paid, approved, present, submitted, pass, published.
  final Color success;

  /// In-between states: pending, late, draft, partially paid, entered.
  final Color warning;

  /// Negative states: absent, rejected, failed, closed, cancelled.
  final Color danger;

  /// Neutral-awaiting states: leave, scheduled, not submitted.
  final Color info;

  final Color onSuccess;
  final Color onWarning;
  final Color onDanger;
  final Color onInfo;

  /// Accent gradient for hero/header surfaces (primary → primary-dark).
  final List<Color> primaryGradient;

  /// Secondary accent gradient (accent → accent-end).
  final List<Color> accentGradient;

  static AppThemeColors light() {
    const success = Color(0xFF10B981);
    const warning = Color(0xFFF59E0B);
    const danger = Color(0xFFEF4444);
    const info = Color(0xFF06B6D4);
    return AppThemeColors(
      success: success,
      warning: warning,
      danger: danger,
      info: info,
      onSuccess: Colors.white,
      onWarning: Colors.white,
      onDanger: Colors.white,
      onInfo: Colors.white,
      primaryGradient: const [Color(0xFF2563EB), Color(0xFF14B8A6), Color(0xFF06B6D4)],
      accentGradient: const [Color(0xFF14B8A6), Color(0xFF06B6D4)],
    );
  }

  static AppThemeColors dark() {
    const success = Color(0xFF34D399);
    const warning = Color(0xFFFBBF24);
    const danger = Color(0xFFF87171);
    const info = Color(0xFF22D3EE);
    return AppThemeColors(
      success: success,
      warning: warning,
      danger: danger,
      info: info,
      onSuccess: const Color(0xFF052E16),
      onWarning: const Color(0xFF451A03),
      onDanger: const Color(0xFF450A0A),
      onInfo: const Color(0xFF082F49),
      primaryGradient: const [Color(0xFF3B82F6), Color(0xFF2DD4BF), Color(0xFF22D3EE)],
      accentGradient: const [Color(0xFF2DD4BF), Color(0xFF22D3EE)],
    );
  }

  /// Build the extension for an accent theme in the given brightness.
  static AppThemeColors of(
    AppColorTheme t, {
    required Brightness brightness,
  }) {
    final isDark = brightness == Brightness.dark;
    final base = isDark ? dark() : light();
    final primary = isDark ? t.darkPrimary : t.primary;
    final accent = isDark ? t.darkAccent : t.accent;
    final accentEnd = isDark ? t.darkAccentEnd : t.accentEnd;
    return AppThemeColors(
      success: base.success,
      warning: base.warning,
      danger: base.danger,
      info: base.info,
      onSuccess: base.onSuccess,
      onWarning: base.onWarning,
      onDanger: base.onDanger,
      onInfo: base.onInfo,
      primaryGradient: [primary, accent, accentEnd],
      accentGradient: [accent, accentEnd],
    );
  }

  /// Soft container tint derived from a solid color, for chips/backgrounds.
  Color container(Color color) => color.withValues(alpha: 0.14);

  @override
  AppThemeColors copyWith({
    Color? success,
    Color? warning,
    Color? danger,
    Color? info,
    Color? onSuccess,
    Color? onWarning,
    Color? onDanger,
    Color? onInfo,
    List<Color>? primaryGradient,
    List<Color>? accentGradient,
  }) {
    return AppThemeColors(
      success: success ?? this.success,
      warning: warning ?? this.warning,
      danger: danger ?? this.danger,
      info: info ?? this.info,
      onSuccess: onSuccess ?? this.onSuccess,
      onWarning: onWarning ?? this.onWarning,
      onDanger: onDanger ?? this.onDanger,
      onInfo: onInfo ?? this.onInfo,
      primaryGradient: primaryGradient ?? this.primaryGradient,
      accentGradient: accentGradient ?? this.accentGradient,
    );
  }

  @override
  AppThemeColors lerp(ThemeExtension<AppThemeColors>? other, double t) {
    if (other is! AppThemeColors) return this;
    List<Color> lerpList(List<Color> a, List<Color> b) => [
          for (var i = 0; i < a.length; i++)
            Color.lerp(a[i], b[i % b.length], t)!,
        ];
    return AppThemeColors(
      success: Color.lerp(success, other.success, t)!,
      warning: Color.lerp(warning, other.warning, t)!,
      danger: Color.lerp(danger, other.danger, t)!,
      info: Color.lerp(info, other.info, t)!,
      onSuccess: Color.lerp(onSuccess, other.onSuccess, t)!,
      onWarning: Color.lerp(onWarning, other.onWarning, t)!,
      onDanger: Color.lerp(onDanger, other.onDanger, t)!,
      onInfo: Color.lerp(onInfo, other.onInfo, t)!,
      primaryGradient: lerpList(primaryGradient, other.primaryGradient),
      accentGradient: lerpList(accentGradient, other.accentGradient),
    );
  }
}

/// Quick access: `context.appColors` → the app's [AppThemeColors].
extension AppColorsX on BuildContext {
  AppThemeColors get appColors => Theme.of(this).extension<AppThemeColors>()!;
}