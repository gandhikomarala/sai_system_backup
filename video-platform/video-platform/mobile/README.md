# Video Platform — Mobile App (MVP slice)

Real, runnable Flutter app implementing the candidate-facing recording flow:

- OTP login (talks to the backend's `/api/auth/otp/*`), JWT stored in secure storage,
  auto-refresh on 401
- Camera recording (back camera, high resolution) with a live elapsed-time overlay
- **30-minute buzzer**: plays a sound and shows a banner exactly at 30:00, recording continues
- **Mandatory category tagging** — a blocking dialog before a recording can be queued
- **Persistent, resumable upload queue** — recordings survive app restart, retry up to 5
  times, skip cleanly when offline, resume when connectivity returns

## Setup

```bash
flutter pub get
```

Add a short alert sound at `assets/sounds/buzzer.mp3` (see the placeholder note in that folder).

Point `AppConstants.apiBaseUrl` (in `lib/core/constants.dart`) at your backend:
- Android emulator → backend on host machine: `http://10.0.2.2:4000/api` (already set)
- Physical device: your machine's LAN IP, e.g. `http://192.168.1.20:4000/api`
- iOS simulator: `http://localhost:4000/api`

Run:

```bash
flutter run
```

## What's deliberately NOT in this slice

Voice commands ("start/stop recording"), background upload when the app is fully
killed (needs `workmanager`/`flutter_background_service` wired to the same queue),
video compression before upload, GPS auto-capture (permission is requested but the
coordinates aren't read yet), and the vendor-assignment flow (candidate → vendor
linking is currently a placeholder constant in `recording_screen.dart`).

Each of these plugs into the existing structure — `RecordingController` for voice
commands, `UploadQueue` for background/compression — without a rewrite.
