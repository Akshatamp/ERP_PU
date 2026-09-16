# CampusOS Mobile App

Native Flutter app for the Haegl CampusOS ERP — currently covering
**Student** and **Faculty** roles (v1). Other roles use the web app.

- Flutter **3.41.9** (stable) · Dart 3.11.5 — pin this version in CI/Codemagic
- Backend: the existing Django/DRF API (JWT auth), no separate backend

## Run

```bash
cd mobile_app

# Against local Django:
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000/api

# Against production:
flutter run --dart-define=API_BASE_URL=https://campusos.haegl.in/api
```

Without `--dart-define` the app defaults to `https://campusos.haegl.in/api`.

## Build a distributable APK

```bash
flutter build apk --release
# Output: build/app/outputs/flutter-apk/app-release.apk
```

(Release signing lands in Phase 8; the debug-signed release APK is fine for
internal testing.)

## Test / analyze

```bash
flutter analyze
flutter test
```

## Troubleshooting

**`firebase_core_web ... The method 'isA' isn't defined for the type 'Object'`**
You built/ran the app for a **web** device (Chrome/Edge). This app targets
Android + iOS only — web was never configured. `firebase_core_web` (a
transitive dep of `firebase_core`) is compiled only for web targets and is
currently incompatible with Dart 3.11; Android/iOS builds never touch it.
Fix: select an Android device (`flutter devices` — e.g. the Realme via USB
or the running emulator) instead of Chrome/Edge.

## Structure

```
lib/
├── core/            config, network (Dio + auth interceptor), storage, widgets
├── theme/           Material 3 theme
├── routing/         go_router with role-based redirect
├── features/        auth, home, profile, shell, unsupported (+ future features)
└── shared/models/   AppUser and shared models
```

## Phase status

- [x] Phase 1 — Environment, scaffold, auth, navigation shell
- [x] Phase 2 — Dashboards (student + faculty)
- [x] Phase 3 — Timetable, subjects, notifications + FCM
- [x] Phase 4 — Attendance
- [x] Phase 5 — Assignments
- [x] Phase 6 — Study materials + documents
- [x] Phase 7 — Exams & results
- [x] Phase 8 — Fees, leaves, payslips (release signing + store pass pending)
