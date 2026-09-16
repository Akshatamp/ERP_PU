import 'package:flutter_test/flutter_test.dart';
import 'package:campusos/core/network/api_exception.dart';
import 'package:campusos/shared/models/user.dart';

void main() {
  group('ApiException.extractErrorMessage', () {
    test('extracts top-level detail', () {
      expect(
        ApiException.extractErrorMessage(
          {'detail': 'Invalid email or password.'},
        ),
        'Invalid email or password.',
      );
    });

    test('extracts error key', () {
      expect(
        ApiException.extractErrorMessage({'error': 'Something broke.'}),
        'Something broke.',
      );
    });

    test('extracts non_field_errors list', () {
      expect(
        ApiException.extractErrorMessage({
          'non_field_errors': ['First problem.', 'Second problem.'],
        }),
        'First problem. Second problem.',
      );
    });

    test('extracts first field error', () {
      expect(
        ApiException.extractErrorMessage({
          'email': ['Email or username is required.'],
        }),
        'Email or username is required.',
      );
    });

    test('falls back on unknown shape', () {
      expect(
        ApiException.extractErrorMessage(42, statusCode: 403),
        'You do not have permission to perform this action.',
      );
    });
  });

  group('AppUser.fromJson', () {
    final json = {
      'id': 7,
      'username': 'student.one',
      'email': 'student@puc.edu',
      'first_name': 'Asha',
      'last_name': 'K',
      'role_name': 'Student',
      'institution_name': 'PUC',
      'student_profile': {
        'id': 3,
        'student_id': 'STU001',
        'roll_number': '12',
        'academic_year': 1,
        'program': 2,
        'current_year': 3,
        'current_section': 4,
      },
      'employee_profile': null,
    };

    test('maps identity and role', () {
      final user = AppUser.fromJson(json);
      expect(user.id, 7);
      expect(user.fullName, 'Asha K');
      expect(user.role, AppRole.student);
      expect(user.isStudent, isTrue);
      expect(user.studentProfile?.currentSectionId, 4);
    });

    test('tolerates missing fields', () {
      final user = AppUser.fromJson({'id': 1});
      expect(user.username, '');
      expect(user.role, AppRole.other);
      expect(user.studentProfile, isNull);
    });

    test('faculty role and display names', () {
      expect(
        AppUser.fromJson({'id': 1, 'role_name': 'Faculty'}).role,
        AppRole.faculty,
      );
      expect(
        AppUser.fromJson({'id': 1, 'role_name': 'Head of Department'}).role,
        AppRole.other,
      );
    });
  });
}
