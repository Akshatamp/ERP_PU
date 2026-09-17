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
  int _status = -1; // -1 all, 0 unverified, 1 verified
  String _query = '';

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
          var filtered = _type.isEmpty
              ? list
              : list.where((d) => d.type == _type).toList();
          if (_status >= 0) {
            final wantVerified = _status == 1;
            filtered = filtered
                .where((d) => d.isVerified == wantVerified)
                .toList();
          }
          if (_query.isNotEmpty) {
            final q = _query.toLowerCase();
            filtered = filtered
                .where((d) => d.fileName.toLowerCase().contains(q))
                .toList();
          }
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
              Padding(
                padding: const EdgeInsets.fromLTRB(12, 4, 12, 4),
                child: FilterChips<int>(
                  choices: const {-1: 'All status', 0: 'Pending', 1: 'Verified'},
                  selected: _status,
                  onSelected: (s) => setState(() => _status = s),
                ),
              ),
              Padding(
                padding: const EdgeInsets.fromLTRB(12, 4, 12, 4),
                child: TextField(
                  decoration: const InputDecoration(
                    isDense: true,
                    hintText: 'Search documents...',
                    prefixIcon: Icon(Icons.search, size: 20),
                    border: OutlineInputBorder(),
                  ),
                  onChanged: (v) => setState(() => _query = v),
                ),
              ),
              Expanded(
                child: filtered.isEmpty
                    ? ListView(
                        children: [
                          SizedBox(
                            height: _type.isEmpty && _status < 0 && _query.isEmpty
                                ? 120
                                : 60,
                          ),
                          EmptyView(
                            icon: Icons.description_outlined,
                            message: _type.isEmpty && _status < 0 && _query.isEmpty
                                ? 'No documents on file yet — the office '
                                      'uploads them and they appear here.'
                                : 'No documents match this filter.',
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
