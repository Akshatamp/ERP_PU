import 'package:campusos/core/widgets/common.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('StatCard lays out inside an unbounded-height scroll view', (
    tester,
  ) async {
    // Regression: StatCard's Spacer is flex, which throws
    // "RenderFlex children have non-zero flex but incoming height
    // constraints are unbounded" during layout when the card sits in a
    // Row > Expanded inside a vertical ListView (faculty dashboard).
    // The aborted layout left the viewport half-laid-out, so the NEXT frame
    // crashed in paint with "Null check operator used on a null value"
    // (RenderViewportBase._paintContents).
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: ListView(
            children: [
              Row(
                children: [
                  Expanded(
                    child: StatCard(
                      label: "Today's classes",
                      value: '3',
                      icon: Icons.co_present_outlined,
                    ),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );

    expect(tester.takeException(), isNull);
  });

  testWidgets('StatCard row as built on the faculty dashboard', (tester) async {
    // Mirrors the exact first child of the dashboard ListView:
    // Row > Expanded > StatCard, no IntrinsicHeight (IntrinsicHeight is
    // incompatible with the LayoutBuilder inside StatCard — it would throw
    // "LayoutBuilder does not support returning intrinsic dimensions").
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: ListView(
            children: [
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Expanded(
                    child: StatCard(
                      label: "Today's classes",
                      value: '3',
                      icon: Icons.co_present_outlined,
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: StatCard(
                      label: 'Allocated sections',
                      value: '2',
                      icon: Icons.account_tree_outlined,
                    ),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );

    expect(tester.takeException(), isNull);
  });

  testWidgets('StatCard 2x2 grid lays out without overlapping', (tester) async {
    // Regression: cards used Flexible + Spacer inside a 104px grid cell, so
    // value/label texts shrank to nothing and painted over their neighbours.
    // The grid cell must be tall enough and the card content rigid, so no
    // RenderFlex "overflowed" / overlap happens on a phone-sized screen.
    tester.view.physicalSize = const Size(400, 800);
    tester.view.devicePixelRatio = 2.0;
    addTearDown(tester.view.reset);

    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: ListView(
            children: [
              GridView(
                shrinkWrap: true,
                physics: const NeverScrollableScrollPhysics(),
                padding: EdgeInsets.zero,
                gridDelegate:
                    const SliverGridDelegateWithFixedCrossAxisCount(
                      crossAxisCount: 2,
                      mainAxisSpacing: 10,
                      crossAxisSpacing: 10,
                      mainAxisExtent: 140,
                    ),
                children: const [
                  StatCard(
                    label: "Today's classes",
                    icon: Icons.co_present_outlined,
                    value: '3',
                  ),
                  StatCard(
                    label: 'Attendance',
                    icon: Icons.fact_check_outlined,
                    value: '54.5%',
                    sub: '3 subjects',
                  ),
                  StatCard(
                    label: 'Pending assignments',
                    icon: Icons.pending_actions_outlined,
                    value: '2',
                    sub: 'Due soon',
                  ),
                  StatCard(
                    label: 'Unread notices',
                    icon: Icons.notifications_active_outlined,
                    value: '7',
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );

    expect(tester.takeException(), isNull);
  });

  testWidgets('Compact StatCards fit the dashboard 92px grid cells', (
    tester,
  ) async {
    // Regression: the compact tier + 92px `mainAxisExtent` (student/faculty
    // dashboard stat grids) must lay out rigid content (icon → value →
    // label → sub) without RenderFlex overflow at the smaller cell height.
    tester.view.physicalSize = const Size(400, 900);
    tester.view.devicePixelRatio = 2.0;
    addTearDown(tester.view.reset);

    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: ListView(
            children: [
              GridView(
                shrinkWrap: true,
                physics: const NeverScrollableScrollPhysics(),
                padding: EdgeInsets.zero,
                gridDelegate:
                    const SliverGridDelegateWithFixedCrossAxisCount(
                      crossAxisCount: 2,
                      mainAxisSpacing: 10,
                      crossAxisSpacing: 10,
                      mainAxisExtent: 92,
                    ),
                children: const [
                  StatCard(
                    label: "Today's classes",
                    icon: Icons.co_present_outlined,
                    value: '3',
                    compact: true,
                  ),
                  StatCard(
                    label: 'Attendance',
                    icon: Icons.fact_check_outlined,
                    value: '54.5%',
                    sub: '3 subjects',
                    compact: true,
                  ),
                  StatCard(
                    label: 'Pending assignments',
                    icon: Icons.pending_actions_outlined,
                    value: '2',
                    sub: 'Due soon',
                    compact: true,
                  ),
                  StatCard(
                    label: 'Pending leaves',
                    icon: Icons.beach_access_outlined,
                    value: '1',
                    compact: true,
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );

    expect(tester.takeException(), isNull);
  });
}
