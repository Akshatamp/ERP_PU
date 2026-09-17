import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_exception.dart';
import '../../auth/presentation/auth_controller.dart';

/// Shown when a Student-role login has no linked `Student` record —
/// the backend rejects attendance/assignments/fees data for such
/// accounts ("No student profile is linked to this account").
///
/// This is a data-setup issue on the college side (the account was
/// created without an admission record), not something the app can fix.
/// "Check again" re-fetches the profile so the user recovers as soon
/// as the administration links it.
class NoStudentProfileScreen extends ConsumerStatefulWidget {
  const NoStudentProfileScreen({super.key});

  @override
  ConsumerState<NoStudentProfileScreen> createState() =>
      _NoStudentProfileScreenState();
}

class _NoStudentProfileScreenState
    extends ConsumerState<NoStudentProfileScreen> {
  bool _checking = false;

  Future<void> _checkAgain() async {
    setState(() => _checking = true);
    try {
      await ref.read(authControllerProvider.notifier).refreshUser();
      // Success -> the router redirect sends the now-profiled student
      // into the student shell automatically.
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(ApiException.from(e).message)),
        );
      }
    } finally {
      if (mounted) setState(() => _checking = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('CampusOS Mobile')),
      body: Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Icon(
                Icons.person_off_outlined,
                size: 64,
                color: Theme.of(context).colorScheme.outline,
              ),
              const SizedBox(height: 16),
              Text(
                'No student profile linked',
                style: Theme.of(context).textTheme.titleLarge,
              ),
              const SizedBox(height: 8),
              Text(
                'This account is registered as a student, but no student '
                'record (admission) is linked to it yet. Attendance, '
                'assignments and fees cannot be shown until the college '
                'administration links your profile.',
                textAlign: TextAlign.center,
                style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                  color: Theme.of(context).colorScheme.onSurfaceVariant,
                ),
              ),
              const SizedBox(height: 24),
              FilledButton.tonal(
                onPressed: _checking ? null : _checkAgain,
                child: _checking
                    ? const SizedBox(
                        width: 18,
                        height: 18,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : const Text('Check again'),
              ),
              const SizedBox(height: 8),
              TextButton(
                onPressed: () =>
                    ref.read(authControllerProvider.notifier).logout(),
                child: const Text('Logout'),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
