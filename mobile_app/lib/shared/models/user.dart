/// The authenticated user — mirrors `UserListSerializer`
/// (`accounts/serializers.py`) which is what `/api/auth/login/` and
/// `/api/auth/me/` return.
///
/// Fields are nullable unless proven always-present: the parser is
/// deliberately tolerant of missing/null values and string/int id mixes.
class AppUser {
  const AppUser({
    required this.id,
    this.username = '',
    this.email = '',
    this.firstName = '',
    this.lastName = '',
    this.roleName = '',
    this.roleSlug = '',
    this.institutionName,
    this.institutionFullName,
    this.institutionLogo,
    this.phone,
    this.profilePicture,
    this.isActive = true,
    this.studentProfile,
    this.employeeProfile,
  });

  final int id;
  final String username;
  final String email;
  final String firstName;
  final String lastName;

  /// Display name from `role.display_name` (e.g. "Student", "Faculty",
  /// "Head of Department") — NOT the slug.
  final String roleName;

  /// Role slug from a nested `role` object when the API provides one
  /// (e.g. "student", "faculty"). Falls back to parsing `roleName`.
  final String roleSlug;

  final String? institutionName;
  final String? institutionFullName;
  final String? institutionLogo;
  final String? phone;
  final String? profilePicture;
  final bool isActive;
  final StudentProfile? studentProfile;
  final EmployeeProfile? employeeProfile;

  String get fullName => '$firstName $lastName'.trim();

  String get initials {
    final f = firstName.isNotEmpty ? firstName[0] : '';
    final l = lastName.isNotEmpty ? lastName[0] : '';
    final result = (f + l).toUpperCase();
    return result.isNotEmpty
        ? result
        : (username.isNotEmpty ? username[0].toUpperCase() : '?');
  }

  AppRole get role {
    final slug = roleSlug.toLowerCase().trim();
    if (slug == 'student') return AppRole.student;
    if (slug == 'faculty' || slug == 'lecturer') return AppRole.faculty;
    final normalized = roleName.toLowerCase().trim();
    const facultyNames = {
      'faculty',
      'lecturer',
      'teaching staff',
      'teaching',
      'instructor',
      'professor',
    };
    if (normalized == 'student') return AppRole.student;
    if (facultyNames.contains(normalized)) return AppRole.faculty;
    return AppRole.other;
  }

  bool get isStudent => role == AppRole.student;
  bool get isFaculty => role == AppRole.faculty;

  factory AppUser.fromJson(Map<String, dynamic> json) {
    int? asId(dynamic v) =>
        v is int ? v : (v is String ? int.tryParse(v) : null);

    final role = json['role'];
    final roleSlug = role is Map<String, dynamic>
        ? role['name'] as String? ?? ''
        : (role is String ? role : '');

    return AppUser(
      id: asId(json['id']) ?? 0,
      username: json['username'] as String? ?? '',
      email: json['email'] as String? ?? '',
      firstName: json['first_name'] as String? ?? '',
      lastName: json['last_name'] as String? ?? '',
      roleName: json['role_name'] as String? ?? '',
      roleSlug: roleSlug,
      institutionName: json['institution_name'] as String?,
      institutionFullName: json['institution_full_name'] as String?,
      institutionLogo: json['institution_logo'] as String?,
      phone: json['phone'] as String?,
      profilePicture: json['profile_picture'] as String?,
      isActive: json['is_active'] is bool ? json['is_active'] as bool : true,
      studentProfile: json['student_profile'] is Map<String, dynamic>
          ? StudentProfile.fromJson(
              json['student_profile'] as Map<String, dynamic>,
            )
          : null,
      employeeProfile: json['employee_profile'] is Map<String, dynamic>
          ? EmployeeProfile.fromJson(
              json['employee_profile'] as Map<String, dynamic>,
            )
          : null,
    );
  }

  Map<String, dynamic> toJson() => {
    'id': id,
    'username': username,
    'email': email,
    'first_name': firstName,
    'last_name': lastName,
    'role_name': roleName,
    'role_slug': roleSlug,
    'institution_name': institutionName,
    'institution_full_name': institutionFullName,
    'institution_logo': institutionLogo,
    'phone': phone,
    'profile_picture': profilePicture,
    'is_active': isActive,
    'student_profile': studentProfile?.toJson(),
    'employee_profile': employeeProfile?.toJson(),
  };
}

class StudentProfile {
  const StudentProfile({
    required this.id,
    this.studentId,
    this.rollNumber,
    this.academicYearId,
    this.programId,
    this.currentYearId,
    this.currentSectionId,
  });

  final int id;

  /// Registration code shown on screen (e.g. "STU2024001").
  final String? studentId;
  final String? rollNumber;

  /// FK ids used to scope API queries (timetable, attendance, exams).
  final int? academicYearId;
  final int? programId;
  final int? currentYearId;
  final int? currentSectionId;

  factory StudentProfile.fromJson(Map<String, dynamic> json) {
    int? asId(dynamic v) =>
        v is int ? v : (v is String ? int.tryParse(v) : null);

    return StudentProfile(
      id: asId(json['id']) ?? 0,
      studentId: json['student_id'] as String?,
      rollNumber: json['roll_number'] as String?,
      academicYearId: asId(json['academic_year']),
      programId: asId(json['program']),
      currentYearId: asId(json['current_year']),
      currentSectionId: asId(json['current_section']),
    );
  }

  Map<String, dynamic> toJson() => {
    'id': id,
    'student_id': studentId,
    'roll_number': rollNumber,
    'academic_year': academicYearId,
    'program': programId,
    'current_year': currentYearId,
    'current_section': currentSectionId,
  };
}

class EmployeeProfile {
  const EmployeeProfile({
    required this.id,
    this.employeeId,
    this.departmentId,
    this.departmentName,
  });

  final int id;

  /// HR code (e.g. "EMP0007").
  final String? employeeId;
  final int? departmentId;
  final String? departmentName;

  factory EmployeeProfile.fromJson(Map<String, dynamic> json) {
    int? asId(dynamic v) =>
        v is int ? v : (v is String ? int.tryParse(v) : null);
    final dept = json['department'];

    return EmployeeProfile(
      id: asId(json['id']) ?? 0,
      employeeId: json['employee_id'] as String?,
      departmentId: dept is Map<String, dynamic> ? asId(dept['id']) : null,
      departmentName: dept is Map<String, dynamic>
          ? dept['name'] as String?
          : null,
    );
  }

  Map<String, dynamic> toJson() => {
    'id': id,
    'employee_id': employeeId,
    'department': departmentId != null
        ? {'id': departmentId, 'name': departmentName}
        : null,
  };
}

enum AppRole { student, faculty, other }
