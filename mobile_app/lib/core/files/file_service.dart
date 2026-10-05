import 'dart:io';

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:open_filex/open_filex.dart';
import 'package:path_provider/path_provider.dart';
import 'package:share_plus/share_plus.dart';

import '../network/api_exception.dart';
import '../network/dio_client.dart';

/// Authenticated file download + open/share for the CampusOS app.
///
/// All files route through DRF download endpoints (never raw `/media/`
/// URLs — those bypass permissions and are DEBUG-only). Bytes are fetched
/// with the Bearer token, saved under the app's documents directory and
/// opened with the platform viewer. Share uses the system share sheet.
class FileService {
  FileService(this._dio);

  final Dio _dio;

  /// Adds the Bearer token and fetches [urlPath] as bytes. Failures become
  /// [ApiException]s so screens can show the server's actual message
  /// (e.g. `{"error": "Failed to generate PDF: ..."}` on a 500) instead of a
  /// blanket "could not open" snackbar.
  Future<List<int>> _fetch(
    String urlPath, {
    void Function(int received, int total)? onProgress,
  }) async {
    try {
      final response = await _dio.get<List<int>>(
        urlPath,
        options: Options(responseType: ResponseType.bytes),
        onReceiveProgress: onProgress,
      );
      return response.data ?? const [];
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    }
  }

  /// True when [bytes] are a real PDF (`%PDF` magic header).
  static bool _isPdf(List<int> bytes) =>
      bytes.length >= 4 &&
      bytes[0] == 0x25 &&
      bytes[1] == 0x50 &&
      bytes[2] == 0x44 &&
      bytes[3] == 0x46;

  /// Saves [bytes] under the app documents dir as [fileName].
  Future<File> _save(List<int> bytes, String fileName) async {
    final dir = await getApplicationDocumentsDirectory();
    final safe = fileName
        .split(Platform.pathSeparator)
        .last
        .replaceAll(RegExp(r'[\\/:*?"<>|]'), '_');
    final file = File('${dir.path}/campusos_$safe');
    await file.writeAsBytes(bytes);
    return file;
  }

  /// Downloads the file and opens it with the platform viewer. If the
  /// device has no handler (e.g. no PDF reader), fall back to the system
  /// share sheet so the file can still be opened/saved/printed.
  Future<void> downloadAndOpen(
    String urlPath, {
    String? fileName,
    void Function(int received, int total)? onProgress,
  }) async {
    // Default progress callback if none provided
    final progressCallback = onProgress ?? (received, total) {
      // Progress callback for download monitoring
      // Could be extended to show progress to UI in the future
    };
    
    final bytes = await _fetch(urlPath, onProgress: progressCallback);
    final name = fileName ?? urlPath.split('/').last.split('?').first;
    // PDFs are the only files that must be exactly what the server sent —
    // when a backend error page (HTML/JSON) lands as "bytes", refuse to
    // write a corrupt .pdf and surface the real problem instead. Non-PDF
    // downloads (images, docs, videos) are stored as-is.
    if (name.toLowerCase().endsWith('.pdf') && !_isPdf(bytes)) {
      throw ApiException(
        'The download didn\'t arrive as a valid PDF. The server may have '
        'failed to generate it — please try again or contact the admin.',
      );
    }
    final file = await _save(bytes, name);
    final res = await OpenFilex.open(file.path);
    if (res.type == ResultType.done) return;
    // No app is registered to open this file type → let the user share it
    // (open-with / save / print) instead of failing silently.
    final share = await SharePlus.instance.share(
      ShareParams(files: [XFile(file.path)], text: name),
    );
    if (share.status == ShareResultStatus.unavailable) {
      throw ApiException(
        'No app could open or share this file (${res.message}).',
      );
    }
  }

  /// Downloads the file and opens the system share sheet for it.
  Future<void> downloadAndShare(String urlPath, {String? fileName}) async {
    final bytes = await _fetch(urlPath);
    final name = fileName ?? urlPath.split('/').last.split('?').first;
    final file = await _save(bytes, name);
    await SharePlus.instance.share(
      ShareParams(files: [XFile(file.path)], text: name),
    );
  }
}

final fileServiceProvider = Provider<FileService>((ref) {
  ref.keepAlive();
  return FileService(ref.watch(dioProvider));
});
