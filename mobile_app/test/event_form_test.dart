import 'package:campusos/features/events/data/event_repository.dart';
import 'package:campusos/features/events/presentation/event_form_screen.dart';
import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

class _FakeEventRepository extends EventRepository {
  _FakeEventRepository() : super(Dio(BaseOptions()));

  EventDraft? createdDraft;
  final List<int> publishIds = [];
  final List<EventDraft> updates = [];

  EventItem _event(EventDraft draft, {bool published = false}) => EventItem(
    id: 1,
    title: draft.title,
    description: draft.description,
    startAt: draft.startAt.toIso8601String(),
    endAt: draft.endAt?.toIso8601String(),
    venue: draft.venue,
    status: published ? 'published' : 'draft',
    isGlobal: draft.isGlobal,
    targetRoles: draft.targetRoles,
    targetDepartments: draft.targetDepartments,
    targetSections: draft.targetSections,
    targetRoleNames: const [],
    targetDepartmentNames: const [],
    targetSectionNames: const [],
    images: const [],
    createdBy: null,
    createdByName: '',
  );

  @override
  Future<EventItem> create(EventDraft draft) async {
    createdDraft = draft;
    return _event(draft);
  }

  @override
  Future<EventItem> update(int id, EventDraft draft) async {
    updates.add(draft);
    createdDraft = draft;
    return _event(draft);
  }

  @override
  Future<PublishedEvent> publish(int id) async {
    publishIds.add(id);
    return PublishedEvent(
      event: _event(createdDraft ?? EventDraft(
        title: '',
        description: '',
        venue: '',
        startAt: DateTime(2026),
        endAt: null,
      ), published: true),
      notificationId: 11,
      created: true,
      message: 'Event published.',
    );
  }

  @override
  Future<EventAudienceOptions> audienceOptions() async =>
      const EventAudienceOptions(
        institutionId: 1,
        institutionName: 'Test',
        roles: [],
        departments: [],
        sections: [],
      );
}

class _Host extends StatelessWidget {
  const _Host({required this.repository});

  final _FakeEventRepository repository;

  @override
  Widget build(BuildContext context) {
    return ProviderScope(
      overrides: [
        eventRepositoryProvider.overrideWithValue(repository),
      ],
      child: MaterialApp(
        home: Scaffold(
          body: Center(
            child: Builder(
              builder: (context) => ElevatedButton(
                onPressed: () => Navigator.of(context).push(
                  MaterialPageRoute<void>(
                    builder: (_) => const EventFormScreen(),
                  ),
                ),
                child: const Text('Open form'),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

Future<_FakeEventRepository> _openForm(WidgetTester tester) async {
  tester.view.physicalSize = const Size(1000, 2600);
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.reset);
  final repository = _FakeEventRepository();
  await tester.pumpWidget(_Host(repository: repository));
  await tester.tap(find.text('Open form'));
  await tester.pumpAndSettle();
  expect(find.byType(EventFormScreen), findsOneWidget);
  return repository;
}

void main() {
  testWidgets('new event defaults to whole-institution behind Save & publish',
      (tester) async {
    final repository = await _openForm(tester);

    await tester.enterText(
      find.widgetWithText(TextField, 'Title *'),
      'Campus Fest',
    );
    await tester.tap(find.text('Save & publish'));
    await tester.pumpAndSettle();

    expect(repository.createdDraft, isNotNull);
    expect(repository.createdDraft!.isGlobal, isTrue);
    expect(repository.createdDraft!.title, 'Campus Fest');
    expect(repository.publishIds, [1]);
    expect(find.text('Event published.'), findsOneWidget);
  });

  testWidgets(
      'Save & publish with no audience auto-promotes to whole institution',
      (tester) async {
    final repository = await _openForm(tester);

    // Turn "Whole institution" off and leave the audience empty.
    await tester.enterText(
      find.widgetWithText(TextField, 'Title *'),
      'Alumni Meet',
    );
    await tester.tap(find.byType(SwitchListTile));
    await tester.pumpAndSettle();
    expect(find.text('No audience options available.'), findsOneWidget);

    await tester.tap(find.text('Save & publish'));
    await tester.pumpAndSettle();

    expect(repository.publishIds, [1]);
    expect(repository.createdDraft!.isGlobal, isTrue);
    expect(
      find.text('Event published to the whole institution.'),
      findsOneWidget,
    );
  });

  testWidgets('plain Save keeps the event as a draft', (tester) async {
    final repository = await _openForm(tester);

    await tester.enterText(
      find.widgetWithText(TextField, 'Title *'),
      'Draft Event',
    );
    await tester.tap(find.widgetWithText(OutlinedButton, 'Save'));
    await tester.pumpAndSettle();

    expect(repository.createdDraft, isNotNull);
    expect(repository.publishIds, isEmpty);
    expect(repository.createdDraft!.isGlobal, isTrue);
    expect(find.text('Event saved.'), findsOneWidget);
  });
}