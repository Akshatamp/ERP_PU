import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../notifications/data/notification_repository.dart';

/// One destination in the bottom navigation bar.
class AppTab {
  const AppTab({
    required this.label,
    required this.icon,
    required this.selectedIcon,
  });

  final String label;
  final IconData icon;
  final IconData selectedIcon;
}

/// Bottom-navigation shell used by both the student and faculty
/// StatefulShellRoute branches.
class AppShell extends ConsumerWidget {
  const AppShell({
    super.key,
    required this.navigationShell,
    required this.tabs,
  });

  final StatefulNavigationShell navigationShell;
  final List<AppTab> tabs;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    // Live unread badge on the Notifications tab; the repository
    // invalidates the count on mark-read/mark-all-read.
    final unread = ref.watch(unreadCountProvider).value ?? 0;
    return Scaffold(
      body: navigationShell,
      bottomNavigationBar: NavigationBar(
        height: 68,
        selectedIndex: navigationShell.currentIndex,
        onDestinationSelected: (index) {
          // Freshen the badge every time the tab is opened. Deferred to
          // the end of the frame — invalidating during the same frame a
          // branch is building makes riverpod schedule a provider refresh
          // with setState on the ProviderScope mid-build, which crashes.
          if (tabs[index].label == 'Alerts') {
            WidgetsBinding.instance.addPostFrameCallback((_) {
              ref.invalidate(unreadCountProvider);
            });
          }
          navigationShell.goBranch(
            index,
            initialLocation: index == navigationShell.currentIndex,
          );
        },
        destinations: [
          for (final tab in tabs)
            NavigationDestination(
              icon: _tabIcon(tab: tab, unread: unread, selected: false),
              selectedIcon: _tabIcon(tab: tab, unread: unread, selected: true),
              label: tab.label,
            ),
        ],
      ),
    );
  }

  Widget _tabIcon({
    required AppTab tab,
    required int unread,
    required bool selected,
  }) {
    final icon = Icon(selected ? tab.selectedIcon : tab.icon);
    if (tab.label == 'Alerts' && unread > 0) {
      return Badge.count(count: unread.clamp(1, 99), child: icon);
    }
    return icon;
  }
}

class AppTabs {
  AppTabs._();

  static const List<AppTab> student = [
    AppTab(label: 'Home', icon: Icons.home_outlined, selectedIcon: Icons.home),
    AppTab(
      label: 'Timetable',
      icon: Icons.calendar_month_outlined,
      selectedIcon: Icons.calendar_month,
    ),
    AppTab(
      label: 'Tasks',
      icon: Icons.assignment_outlined,
      selectedIcon: Icons.assignment,
    ),
    AppTab(
      label: 'Alerts',
      icon: Icons.notifications_outlined,
      selectedIcon: Icons.notifications,
    ),
    AppTab(
      label: 'Profile',
      icon: Icons.person_outline,
      selectedIcon: Icons.person,
    ),
  ];

  static const List<AppTab> faculty = [
    AppTab(label: 'Home', icon: Icons.home_outlined, selectedIcon: Icons.home),
    AppTab(
      label: 'Classes',
      icon: Icons.co_present_outlined,
      selectedIcon: Icons.co_present,
    ),
    AppTab(
      label: 'Tasks',
      icon: Icons.assignment_outlined,
      selectedIcon: Icons.assignment,
    ),
    AppTab(
      label: 'Alerts',
      icon: Icons.notifications_outlined,
      selectedIcon: Icons.notifications,
    ),
    AppTab(
      label: 'Profile',
      icon: Icons.person_outline,
      selectedIcon: Icons.person,
    ),
  ];
}
