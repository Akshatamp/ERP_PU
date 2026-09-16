import 'dart:io';

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:open_filex/open_filex.dart';
import 'package:path_provider/path_provider.dart';
import 'package:share_plus/share_plus.dart';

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

  /// Adds the Bearer token and fetches [urlPath] as bytes.
  Future<List<int>> _fetch(
    String urlPath, {
    void Function(int received, int total)? onProgress,
  }) async {
    final response = await _dio.get<List<int>>(
      urlPath,
      options: Options(responseType: ResponseType.bytes),
      onReceiveProgress: onProgress,
    );
    return response.data ?? const [];
  }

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

  /// Downloads the file and opens it with the platform viewer.
  Future<void> downloadAndOpen(
    String urlPath, {
    String? fileName,
    void Function(int received, int total)? onProgress,
  }) async {
    final bytes = await _fetch(urlPath, onProgress: onProgress);
    final name = fileName ?? urlPath.split('/').last.split('?').first;
    final file = await _save(bytes, name);
    final res = await OpenFilex.open(file.path);
    if (res.type != ResultType.done) {
      throw Exception('No installed app can open this file (${res.message}).');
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
