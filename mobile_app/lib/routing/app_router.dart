import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../features/academic/presentation/faculty_my_subjects_screen.dart';
import '../features/academic/presentation/student_my_subjects_screen.dart';
import '../features/approvals/presentation/faculty_approvals_screen.dart';
import '../features/assignments/presentation/faculty_assignments_screen.dart';
import '../features/assignments/presentation/student_assignments_screen.dart';
import '../features/attendance/presentation/attendance_mark_screen.dart';
import '../features/attendance/presentation/attendance_month_screen.dart';
import '../features/attendance/presentation/attendance_summary_screen.dart';
import '../features/attendance/presentation/daily_summary_screen.dart';
import '../features/attendance/presentation/faculty_classes_screen.dart';
import '../features/attendance/presentation/faculty_daily_attendance_screen.dart';
import '../features/attendance/presentation/faculty_my_summary_screen.dart';
import '../features/attendance/presentation/student_attendance_screen.dart';
import '../features/attendance/presentation/student_daily_summary_screen.dart';
import '../features/auth/presentation/auth_controller.dart';
import '../features/auth/presentation/login_screen.dart';
import '../features/dashboard/presentation/faculty_dashboard.dart';
import '../features/dashboard/presentation/student_dashboard.dart';
import '../features/events/presentation/event_form_screen.dart';
import '../features/events/presentation/faculty_events_screen.dart';
import '../features/events/presentation/student_events_screen.dart';
import '../features/events/data/event_repository.dart';
import '../features/exams/presentation/faculty_exams_screen.dart';
import '../features/exams/presentation/faculty_edit_marks_screen.dart';
import '../features/exams/presentation/faculty_view_marks_screen.dart';
import '../features/exams/presentation/student_exams_screen.dart';
import '../features/exams/presentation/student_results_screen.dart';
import '../features/fees/presentation/student_fees_screen.dart';
import '../features/hr/presentation/faculty_leaves_screen.dart';
import '../features/hr/presentation/faculty_payslips_screen.dart';
import '../features/leaves/presentation/student_leaves_screen.dart';
import '../features/materials/presentation/faculty_materials_screen.dart';
import '../features/materials/presentation/student_documents_screen.dart';
import '../features/materials/presentation/student_materials_screen.dart';
import '../features/notifications/presentation/notifications_screen.dart';
import '../features/profile/presentation/change_password_screen.dart';
import '../features/profile/presentation/edit_profile_screen.dart';
import '../features/profile/presentation/profile_screen.dart';
import '../features/shell/presentation/app_shell.dart';
import '../features/timetable/presentation/timetable_screen.dart';
import '../features/unsupported/presentation/no_student_profile_screen.dart';
import '../features/unsupported/presentation/unsupported_role_screen.dart';
import '../shared/models/user.dart';

/// Role-based redirect:
///  `/` splash while the session restores, then
///  logged out -> `/login`; other-role users -> `/unsupported`;
///  student -> `/student` shell, faculty -> `/faculty` shell.
final appRouterProvider = Provider<GoRouter>((ref) {
  ref.keepAlive();
  final refresh = ValueNotifier<int>(0);
  ref.listen(authControllerProvider, (_, _) => refresh.value++);
  ref.onDispose(refresh.dispose);

  String? redirectLogic(BuildContext context, GoRouterState state) {
    final auth = ref.read(authControllerProvider);
    final loc = state.uri.path;

    // Session restore in flight - hold on the splash until it resolves.
    if (auth.isLoading && !auth.hasValue) {
      return loc == '/' ? null : '/';
    }

    final user = auth.value;

    if (user == null) {
      // Everything except the login screen (including the `/` splash)
      // goes to login once the session has resolved as logged out.
      return loc == '/login' ? null : '/login';
    }

    if (user.role == AppRole.other) {
      return loc == '/unsupported' ? null : '/unsupported';
    }

    // Student login without a linked Student record — every student
    // page (attendance/assignments/fees/...) 400s server-side, so park
    // on a dedicated screen instead of broken pages.
    if (user.isStudent && user.studentProfile == null) {
      return loc == '/no-student-profile' ? null : '/no-student-profile';
    }

    // Top-level (non-tab) screens usable by both roles.
    final shared =
        loc == '/change-password' || loc == '/edit-profile';
    final inShell = loc.startsWith('/student') || loc.startsWith('/faculty');
    if (!inShell && !shared) {
      return user.isStudent ? '/student' : '/faculty';
    }
    return null;
  }

  StatefulShellRoute studentShell() => StatefulShellRoute.indexedStack(
    builder: (context, state, navigationShell) =>
        AppShell(navigationShell: navigationShell, tabs: AppTabs.student),
    branches: [
      StatefulShellBranch(
        routes: [
          GoRoute(
            path: '/student',
            builder: (context, state) => const StudentDashboard(),
          ),
        ],
      ),
      StatefulShellBranch(
        routes: [
          GoRoute(
            path: '/student/timetable',
            builder: (context, state) =>
                const TimetableScreen(isFaculty: false),
          ),
        ],
      ),
      StatefulShellBranch(
        routes: [
          GoRoute(
            path: '/student/assignments',
            builder: (context, state) => const StudentAssignmentsScreen(),
          ),
        ],
      ),
      StatefulShellBranch(
        routes: [
          GoRoute(
            path: '/student/notifications',
            builder: (context, state) => const NotificationsScreen(),
          ),
        ],
      ),
      StatefulShellBranch(
        routes: [
          GoRoute(
            path: '/student/profile',
            builder: (context, state) => const ProfileScreen(),
          ),
        ],
      ),
    ],
  );

  StatefulShellRoute facultyShell() => StatefulShellRoute.indexedStack(
    builder: (context, state, navigationShell) =>
        AppShell(navigationShell: navigationShell, tabs: AppTabs.faculty),
    branches: [
      StatefulShellBranch(
        routes: [
          GoRoute(
            path: '/faculty',
            builder: (context, state) => const FacultyDashboard(),
          ),
        ],
      ),
      StatefulShellBranch(
        routes: [
          GoRoute(
            path: '/faculty/classes',
            builder: (context, state) => const FacultyClassesScreen(),
          ),
        ],
      ),
      StatefulShellBranch(
        routes: [
          GoRoute(
            path: '/faculty/assignments',
            builder: (context, state) => const FacultyAssignmentsScreen(),
          ),
        ],
      ),
      StatefulShellBranch(
        routes: [
          GoRoute(
            path: '/faculty/notifications',
            builder: (context, state) => const NotificationsScreen(),
          ),
        ],
      ),
      StatefulShellBranch(
        routes: [
          GoRoute(
            path: '/faculty/profile',
            builder: (context, state) => const ProfileScreen(),
          ),
        ],
      ),
    ],
  );

  /// Top-level (non-tab) screens the dashboards deep-link into.
  List<GoRoute> featureRoutes() => [
    // --- Student feature screens ---
    GoRoute(
      path: '/student/attendance',
      builder: (context, state) => const StudentAttendanceScreen(),
    ),
    GoRoute(
      path: '/student/attendance/daily',
      builder: (context, state) => const StudentDailySummaryScreen(),
    ),
    GoRoute(
      path: '/student/attendance/month',
      builder: (context, state) => const AttendanceMonthScreen(),
    ),
    GoRoute(
      path: '/student/events',
      builder: (context, state) => const StudentEventsScreen(),
    ),
    GoRoute(
      path: '/student/exams',
      builder: (context, state) => const StudentExamsScreen(),
    ),
    GoRoute(
      path: '/student/results',
      builder: (context, state) => const StudentResultsScreen(),
    ),
    GoRoute(
      path: '/student/materials',
      builder: (context, state) => const StudentMaterialsScreen(),
    ),
    GoRoute(
      path: '/student/documents',
      builder: (context, state) => const StudentDocumentsScreen(),
    ),
    GoRoute(
      path: '/student/fees',
      builder: (context, state) => const StudentFeesScreen(),
    ),
    GoRoute(
      path: '/student/leaves',
      builder: (context, state) => const StudentLeavesScreen(),
    ),
    GoRoute(
      path: '/student/my-subjects',
      builder: (context, state) => const StudentMySubjectsScreen(),
    ),
    // --- Faculty feature screens ---
    GoRoute(
      path: '/faculty/attendance',
      builder: (context, state) => const AttendanceMarkScreen(),
    ),
    GoRoute(
      path: '/faculty/attendance/daily',
      builder: (context, state) => const FacultyDailyAttendanceScreen(),
    ),
    GoRoute(
      path: '/faculty/attendance/daily-summary',
      builder: (context, state) => const DailySummaryScreen(),
    ),
    GoRoute(
      path: '/faculty/attendance/summary',
      builder: (context, state) => const AttendanceSummaryScreen(),
    ),
    GoRoute(
      path: '/faculty/attendance/my-summary',
      builder: (context, state) => const FacultyMySummaryScreen(),
    ),
    GoRoute(
      path: '/faculty/events',
      builder: (context, state) => const FacultyEventsScreen(),
    ),
    GoRoute(
      path: '/faculty/events/edit',
      builder: (context, state) => EventFormScreen(
        event: state.extra is EventItem ? state.extra as EventItem : null,
      ),
    ),
    GoRoute(
      path: '/faculty/exams',
      builder: (context, state) => const FacultyExamsScreen(),
    ),
    GoRoute(
      path: '/faculty/exams/edit-marks',
      builder: (context, state) => const FacultyEditMarksScreen(),
    ),
    GoRoute(
      path: '/faculty/exams/view-marks',
      builder: (context, state) => const FacultyViewMarksScreen(),
    ),
    GoRoute(
      path: '/faculty/materials',
      builder: (context, state) => const FacultyMaterialsScreen(),
    ),
    GoRoute(
      path: '/faculty/my-subjects',
      builder: (context, state) => const FacultyMySubjectsScreen(),
    ),
    GoRoute(
      path: '/faculty/leaves',
      builder: (context, state) => const FacultyLeavesScreen(),
    ),
    GoRoute(
      path: '/faculty/payslips',
      builder: (context, state) => const FacultyPayslipsScreen(),
    ),
    GoRoute(
      path: '/faculty/approvals',
      builder: (context, state) => const FacultyApprovalsScreen(),
    ),
    GoRoute(
      path: '/faculty/timetable',
      builder: (context, state) => const TimetableScreen(isFaculty: true),
    ),
  ];

  return GoRouter(
    initialLocation: '/',
    refreshListenable: refresh,
    redirect: redirectLogic,
    routes: [
      GoRoute(path: '/', builder: (context, state) => const _SplashScreen()),
      GoRoute(path: '/login', builder: (context, state) => const LoginScreen()),
      GoRoute(
        path: '/unsupported',
        builder: (context, state) => const UnsupportedRoleScreen(),
      ),
      GoRoute(
        path: '/no-student-profile',
        builder: (context, state) => const NoStudentProfileScreen(),
      ),
      GoRoute(
        path: '/change-password',
        builder: (context, state) => const ChangePasswordScreen(),
      ),
      GoRoute(
        path: '/edit-profile',
        builder: (context, state) => const EditProfileScreen(),
      ),
      studentShell(),
      facultyShell(),
      ...featureRoutes(),
    ],
  );
});

class _SplashScreen extends StatelessWidget {
  const _SplashScreen();

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Container(
              width: 72,
              height: 72,
              decoration: BoxDecoration(
                color: Theme.of(context).colorScheme.primaryContainer,
                borderRadius: BorderRadius.circular(20),
              ),
              child: Icon(
                Icons.school,
                size: 40,
                color: Theme.of(context).colorScheme.primary,
              ),
            ),
            const SizedBox(height: 16),
            Text('CampusOS', style: Theme.of(context).textTheme.headlineSmall),
            const SizedBox(height: 24),
            const CircularProgressIndicator(),
          ],
        ),
      ),
    );
  }
}
