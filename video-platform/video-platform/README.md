# Video Data Collection Platform — MVP Slice

This is a real, working end-to-end slice of the platform: **OTP login → record
video with a 30-min buzzer → mandatory category tag → resumable background-ish
upload queue → backend stores metadata + file → QC approve/reject → vendor
summary (feeds payment calculation)**.

```
video-platform/
  backend/   Node + Express + TypeScript + Prisma + PostgreSQL
  mobile/    Flutter (Android + iOS) candidate app
```

Start here:
1. `backend/README.md` — get the API running locally (docker compose + Prisma migrate)
2. `mobile/README.md` — point the Flutter app at it and run

## Honest scope note

This slice covers the riskiest, most device-specific parts of the original spec
(camera control, timers, tagging, resumable upload, the core DB schema and auth).
It intentionally does **not** include: admin/vendor web dashboards, payment
automation, AI validation (duplicate/face/object detection), S3/CloudFront,
virus scanning, voice commands, microservices split, Kubernetes, or the full
test suite. None of those require rearchitecting what's here — they're additive.
Tell me which one to build next and I'll build it the same way: real, runnable code.
