import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_exception.dart';
import '../../../core/widgets/common.dart';
import '../../../theme/app_theme.dart';
import '../data/material_repository.dart';

/// The student's own documents (mark sheets, certificates, ...) with a
/// document-type filter.
class StudentDocumentsScreen extends ConsumerStatefulWidget {
  const StudentDocumentsScreen({super.key});

  @override
  ConsumerState<StudentDocumentsScreen> createState() =>
      _StudentDocumentsScreenState();
}

class _StudentDocumentsScreenState extends ConsumerState<StudentDocumentsScreen> {
  String _type = '';

  @override
  Widget build(BuildContext context) {
    final docs = ref.watch(myDocumentsProvider);
    final ac = context.appColors;
    return Scaffold(
      appBar: AppBar(title: const Text('My documents')),
      body: docs.when(
        skipLoadingOnReload: true,
        skipLoadingOnRefresh: true,
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (e, _) => ListView(
          children: [
            const SizedBox(height: 80),
            ErrorRetryView.fromException(
              ApiException.from(e),
              onRetry: () async => ref.invalidate(myDocumentsProvider),
            ),
          ],
        ),
        data: (list) {
          final types = <String>[];
          for (final d in list) {
            final t = d.type;
            if (t.isNotEmpty && !types.contains(t)) types.add(t);
          }
          final filtered = _type.isEmpty
              ? list
              : list.where((d) => d.type == _type).toList();
          return Column(
            children: [
              if (types.isNotEmpty)
                Padding(
                  padding: const EdgeInsets.fromLTRB(12, 10, 12, 4),
                  child: FilterChips<String>(
                    choices: {
                      '': 'All',
                      for (final t in types) t: _docTypeLabel(t),
                    },
                    selected: _type,
                    onSelected: (t) => setState(() => _type = t),
                  ),
                ),
              Expanded(
                child: filtered.isEmpty
                    ? ListView(
                        children: [
                          SizedBox(height: _type.isEmpty ? 120 : 60),
                          EmptyView(
                            icon: Icons.description_outlined,
                            message: _type.isEmpty
                                ? 'No documents on file yet — the office '
                                      'uploads them and they appear here.'
                                : 'No documents of this type yet.',
                          ),
                        ],
                      )
                    : RefreshIndicator(
                        onRefresh: () async =>
                            ref.invalidate(myDocumentsProvider),
                        child: ListView.separated(
                          padding: const EdgeInsets.all(12),
                          itemCount: filtered.length,
                          separatorBuilder: (_, _) => const SizedBox(height: 8),
                          itemBuilder: (context, i) {
                            final d = filtered[i];
                            return Card(
                              margin: EdgeInsets.zero,
                              child: ListTile(
                                leading: Icon(
                                  d.isVerified
                                      ? Icons.verified_outlined
                                      : Icons.pending_outlined,
                                  color: d.isVerified ? ac.success : ac.warning,
                                ),
                                title: Text(
                                  d.fileName.isEmpty
                                      ? _docTypeLabel(d.type)
                                      : d.fileName,
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                ),
                                subtitle: Text(
                                  d.fileName.isEmpty
                                      ? ''
                                      : _docTypeLabel(d.type),
                                ),
                                trailing: const Icon(Icons.open_in_new),
                                onTap: () => _open(context, ref, d),
                              ),
                            );
                          },
                        ),
                      ),
              ),
            ],
          );
        },
      ),
    );
  }

  /// Human label for a document type key.
  String _docTypeLabel(String t) {
    switch (t) {
      case 'certificate':
        return 'Certificate';
      case 'marksheet':
      case 'mark_sheet':
        return 'Mark sheet';
      case 'tc':
        return 'TC';
      case 'id_card':
        return 'ID card';
      case 'other':
        return 'Other';
      default:
        return t.isEmpty ? 'All' : t;
    }
  }

  Future<void> _open(
    BuildContext context,
    WidgetRef ref,
    DocumentItem d,
  ) async {
    final messenger = ScaffoldMessenger.of(context);
    try {
      await ref.read(materialRepositoryProvider).openDocument(d);
    } on ApiException catch (e) {
      messenger.showSnackBar(SnackBar(content: Text(e.message)));
    } catch (_) {
      messenger.showSnackBar(
        const SnackBar(content: Text('Could not open this document.')),
      );
    }
  }
}
