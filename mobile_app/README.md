# CampusOS Mobile App

Native Flutter app for the Haegl CampusOS ERP — currently covering
**Student** and **Faculty** roles (v1). Other roles use the web app.

- Flutter **3.41.9** (stable) · Dart 3.11.5 — pin this version in CI/Codemagic
- Backend: the existing Django/DRF API (JWT auth), no separate backend

## Features

### Common (Student + Faculty)

- **Sign in** — email *or* username + password (JWT access/refresh, silent
  token refresh; session restore on launch)
- **Role-based navigation** — splash → login → Student/Faculty home shell;
  unsupported-role and missing-student-profile guard screens
- **Alerts / notifications** — inbox with live unread badge, mark read /
  mark all read, full-message detail sheet, open attached documents
- **Push notifications** — FCM device registration (armed when Firebase
  `--dart-define`s are supplied; otherwise silently off)
- **Profile** — view/update profile, change password, logout

### Student

- **Dashboard** — greeting, student info card, stat grid (today's classes,
  attendance %, pending assignments, pending leaves), today's classes,
  subject-wise attendance bars, assignment deadlines, upcoming exams,
  recent leaves, quick actions
- **Timetable** — weekly period schedule
- **Attendance** — overall summary, subject-wise %, monthly view
- **Assignments** — list assignments, submit with an attached document,
  exam schedules
- **Exams & results** — exam schedule, marks and results
- **My subjects**
- **Study materials & documents** — browse and open attached files
- **Fees** — fee structure, payments, download receipts
- **Leaves** — apply for leave and track status

### Faculty

- **Dashboard** — faculty info, today's classes, allocated sections,
  pending-task counters (attendance / assignments / marks / leaves),
  self check-in, approvals queues, quick actions
- **Classes** — allocated sections
- **Attendance** — mark class attendance, daily attendance, daily summary,
  attendance %, my summary, self check-in
- **Assignments** — publish assignments, review submissions, evaluate, open
  students' submitted documents
- **Exams** — exam schedule, enter and edit marks, view marks
- **My subjects**
- **Materials** — upload/manage study materials
- **Leave & payslips** — apply for own leave, view payslips
- **Approvals** — approve student leave requests and staff leave
  applications
- **Timetable**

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

## iOS Support

iOS support has been configured but requires a Mac with Xcode to build.

### iOS Configuration Completed:
- ✅ iOS Podfile with Firebase dependencies
- ✅ Info.plist with required permissions (network, notifications, camera, photo library)
- ✅ AppDelegate.swift with Firebase initialization
- ✅ GoogleService-Info.plist placeholder (needs actual Firebase config)
- ✅ iOS app icons generated

### To Build for iOS:

1. **Prerequisites** (on Mac):
   - macOS 13.0+ with Xcode 15+
   - Apple Developer Account ($99/year)
   - CocoaPods installed

2. **Setup Steps**:
   ```bash
   cd mobile_app/ios
   pod install
   open Runner.xcworkspace
   ```

3. **Configure in Xcode**:
   - Set development team and bundle identifier
   - Add Push Notifications capability
   - Add Background Modes capability
   - Replace GoogleService-Info.plist with actual Firebase config

4. **Build**:
   ```bash
   flutter build ios
   ```

**See [IOS_SETUP_GUIDE.md](IOS_SETUP_GUIDE.md) for detailed iOS setup instructions.**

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
