import 'package:intl/intl.dart';

/// Date/time/money formatting used across the app.
///
/// The backend serializes dates as ISO strings (`2026-09-09`, full
/// datetimes in IST). Everything renders in device-local time via `intl`,
/// matching `Asia/Kolkata` on Indian devices.
class Fmt {
  Fmt._();

  static final NumberFormat _money = NumberFormat.currency(
    locale: 'en_IN',
    symbol: '₹',
    decimalDigits: 0,
  );
  static final NumberFormat _money2 = NumberFormat.currency(
    locale: 'en_IN',
    symbol: '₹',
    decimalDigits: 2,
  );

  static final DateFormat _dmy = DateFormat('d MMM yyyy');
  static final DateFormat _dmyFull = DateFormat('EEEE, d MMM yyyy');
  static final DateFormat _dayShort = DateFormat('EEE');
  static final DateFormat _hm = DateFormat('HH:mm');

  /// `₹12,345` (no paise when whole) / `₹12,345.50`.
  static String money(num v) =>
      v == v.roundToDouble() ? _money.format(v) : _money2.format(v);

  /// `9 Sep 2026` from `2026-09-09` or full ISO datetime.
  static String date(dynamic iso) {
    final d = tryParse(iso);
    return d == null ? '—' : _dmy.format(d);
  }

  /// `Tuesday, 9 Sep 2026`.
  static String dateFull(dynamic iso) {
    final d = tryParse(iso);
    return d == null ? '—' : _dmyFull.format(d);
  }

  /// `14:30` from `14:30:00` / ISO datetime.
  static String time(dynamic value) {
    if (value == null) return '—';
    final s = value.toString();
    // Bare time-of-day ("14:30:00") — not a valid DateTime.parse input.
    final bareTime = RegExp(r'^(\d{1,2}):(\d{2})(?::(\d{2}))?$').firstMatch(s);
    if (bareTime != null) {
      final h = int.parse(bareTime.group(1)!);
      final m = bareTime.group(2)!;
      return '${h.toString().padLeft(2, '0')}:$m';
    }
    final d = DateTime.tryParse(s);
    return d == null ? s : _hm.format(d);
  }

  /// Short weekday (`Mon`) — used by timetable day tabs.
  static String weekdayShort(DateTime d) => _dayShort.format(d);

  /// Tolerant parse: accepts `YYYY-MM-DD`, ISO datetime, and the
  /// serialized-elsewhere `YYYY-MM-DDTHH:mm:ss` forms.
  static DateTime? tryParse(dynamic iso) {
    if (iso is DateTime) return iso;
    if (iso == null) return null;
    return DateTime.tryParse(iso.toString());
  }

  /// `2026-09-09` for query params.
  static String isoDate(DateTime d) =>
      '${d.year.toString().padLeft(4, '0')}-'
      '${d.month.toString().padLeft(2, '0')}-'
      '${d.day.toString().padLeft(2, '0')}';

  /// `9.5` → `9.5%`, `9` → `9%`.
  static String percent(num? v) {
    if (v == null) return '—';
    return v == v.roundToDouble()
        ? '${v.round()}%'
        : '${v.toStringAsFixed(1)}%';
  }

  /// `78.0` → `78`, `78.5` → `78.5` (marks display).
  static String marks(num v) =>
      v == v.roundToDouble() ? v.round().toString() : v.toStringAsFixed(1);

  static final _stopwords = {'of', 'and', 'in', 'the', 'with', 'for', 'at', '&'};

  /// `"Physics Chemistry Mathematics Biology"` → `PCMB`.
  /// `"Bachelor of Science"` → `BS`.
  /// Single-word values are kept as-is (e.g. `"Science"` → `Science`).
  static String initials(String text) {
    final words = text
        .replaceAll(RegExp(r'[(\[).,;/&]'), ' ')
        .split(RegExp(r'\s+'))
        .where((w) => w.isNotEmpty)
        .toList();
    if (words.length <= 1) return text.trim();
    return words
        .where((w) => !_stopwords.contains(w.toLowerCase()))
        .map((w) => w[0].toUpperCase())
        .join();
  }
}
