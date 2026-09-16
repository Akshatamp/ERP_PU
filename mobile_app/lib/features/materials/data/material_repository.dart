import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/files/file_service.dart';
import '../../../core/network/dio_client.dart';
import '../../../core/network/paginated.dart';

/// A study material (`/academic/study-materials/...`).
class StudyMaterialItem {
  const StudyMaterialItem({
    required this.id,
    required this.title,
    required this.description,
    required this.type,
    required this.fileName,
    required this.fileUrl,
    required this.fileSize,
    required this.subjectCode,
    required this.subjectName,
    required this.sectionName,
    required this.facultyName,
    required this.uploadedAt,
  });

  final int id;
  final String title;
  final String description;
  final String type;
  final String fileName;
  final String fileUrl;
  final int fileSize;

  /// Human size like "1.2 MB".
  final String subjectCode;
  final String subjectName;
  final String sectionName;
  final String facultyName;
  final String uploadedAt;

  factory StudyMaterialItem.fromJson(Map<String, dynamic> json) =>
      StudyMaterialItem(
        id: _int(json['id']),
        title: json['title'] as String? ?? '',
        description: json['description'] as String? ?? '',
        type: json['material_type'] as String? ?? 'lecture_notes',
        fileName: json['file_name']?.toString() ?? '',
        fileUrl: json['file']?.toString() ?? '',
        fileSize: _int(json['file_size']),
        subjectCode: json['course_subject_code']?.toString() ?? '',
        subjectName: json['course_subject_name']?.toString() ?? '',
        sectionName: json['section_name']?.toString() ?? '',
        facultyName: json['faculty_name']?.toString() ?? '',
        uploadedAt: json['uploaded_at']?.toString() ?? '',
      );

  static int _int(dynamic v) => v is int ? v : int.tryParse('$v') ?? 0;
}

/// A student document (`/student/documents/`).
class DocumentItem {
  const DocumentItem({
    required this.id,
    required this.type,
    required this.fileName,
    required this.fileUrl,
    required this.fileSize,
    required this.isVerified,
    required this.uploadedAt,
  });

  final int id;
  final String type;
  final String fileName;
  final String fileUrl;
  final int fileSize;
  final bool isVerified;
  final String uploadedAt;

  factory DocumentItem.fromJson(Map<String, dynamic> json) => DocumentItem(
    id: _int(json['id']),
    type: (json['document_type'] as String? ?? 'other'),
    fileName: json['file_name']?.toString() ?? json['file']?.toString() ?? '',
    fileUrl: json['file']?.toString() ?? '',
    fileSize: _int(json['file_size']),
    isVerified: json['is_verified'] == true,
    uploadedAt: json['uploaded_at']?.toString() ?? '',
  );

  static int _int(dynamic v) => v is int ? v : int.tryParse('$v') ?? 0;
}

/// Study materials + student documents.
class MaterialRepository {
  MaterialRepository(this._dio, this._files);

  final Dio _dio;
  final FileService _files;

  /// Materials visible to students (`/view/` list endpoint).
  Future<List<StudyMaterialItem>> listForStudent({int? sectionId}) =>
    fetchAllPages(
      _dio,
      '/academic/study-materials/view/',
      queryParameters: {'section': ?sectionId},
      fromJson: StudyMaterialItem.fromJson,
    );

  /// Materials owned by the logged-in faculty.
  Future<List<StudyMaterialItem>> listForFaculty() => fetchAllPages(
    _dio,
    '/academic/study-materials/',
    fromJson: StudyMaterialItem.fromJson,
  );

  /// Faculty uploads a material (multipart).
  Future<void> upload({
    required String title,
    required String description,
    required String type,
    required int courseSubjectId,
    required int sectionId,
    required int academicYearId,
    required String filePath,
    required String fileName,
  }) async {
    final form = FormData();
    form.fields.addAll([
      MapEntry('title', title),
      MapEntry('description', description),
      MapEntry('material_type', type),
      MapEntry('course_subject', '$courseSubjectId'),
      MapEntry('section', '$sectionId'),
      MapEntry('academic_year', '$academicYearId'),
    ]);
    form.files.add(
      MapEntry(
        'file',
        await MultipartFile.fromFile(filePath, filename: fileName),
      ),
    );
    await _dio.post('/academic/study-materials/', data: form);
  }

  /// Deletes one of the caller's materials.
  Future<void> delete(int id) => _dio.delete('/academic/study-materials/$id/');

  /// Download URL routed through the DRF endpoint (auth via header).
  String downloadUrl(StudyMaterialItem m) =>
      '/academic/study-materials/${m.id}/download/';

  /// Student document download endpoint (accepts `?token=`; the Dio
  /// interceptor adds the header instead — same permissions).
  String documentDownloadUrl(DocumentItem d) =>
      '/student/documents/${d.id}/download/';

  /// Opens a material with the platform viewer.
  Future<void> openMaterial(StudyMaterialItem m) =>
      _open(downloadUrl(m), m.fileName);

  /// Opens a student document.
  Future<void> openDocument(DocumentItem d) =>
      _open(documentDownloadUrl(d), d.fileName);

  Future<void> _open(String path, String fallbackName) {
    final name = fallbackName.isNotEmpty ? fallbackName : 'document';
    return _files.downloadAndOpen(path, fileName: name);
  }
}

final materialRepositoryProvider = Provider<MaterialRepository>((ref) {
  ref.keepAlive();
  return MaterialRepository(
    ref.watch(dioProvider),
    ref.watch(fileServiceProvider),
  );
});

/// Materials for students (subject-filterable).
final studentMaterialsProvider = FutureProvider<List<StudyMaterialItem>>((ref) {
  ref.keepAlive();
  return ref.watch(materialRepositoryProvider).listForStudent();
});

/// Materials owned by the logged-in faculty.
final facultyMaterialsProvider = FutureProvider<List<StudyMaterialItem>>((ref) {
  ref.keepAlive();
  return ref.watch(materialRepositoryProvider).listForFaculty();
});

/// The logged-in student's documents.
final myDocumentsProvider = FutureProvider<List<DocumentItem>>((ref) {
  ref.keepAlive();
  final dio = ref.watch(dioProvider);
  return _documents(dio);
});

Future<List<DocumentItem>> _documents(Dio dio) => fetchAllPages(
  dio,
  '/student/documents/',
  fromJson: DocumentItem.fromJson,
);
