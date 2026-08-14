# Video Platform — Backend (MVP slice)

Real, runnable Node/Express/TypeScript/Prisma/Postgres API implementing:

- OTP login (dev bypass code `000000` when `OTP_DEV_BYPASS=true`) + JWT access/refresh tokens
- Vendor creation with auto-generated `VENDOR-001` style codes
- Video upload (multipart) with mandatory category tagging, metadata persistence,
  a duplicate-upload guard, and role-based QC (approve/reject with a required reason)
- Vendor summary endpoint (approved hours, video counts) — the input to payment calculation

Local file storage is used instead of S3 so you can run the whole thing without AWS
credentials. `src/services/upload.service.ts` has the exact swap-in for `multer-s3` when
you're ready to point it at a real bucket.

## Run it

```bash
cp .env.example .env
docker compose up -d postgres
npm install
npx prisma migrate dev --name init
npm run dev
```

API will be on `http://localhost:4000`. Health check: `GET /health`.

## Core flow to test manually

```bash
# 1. Request OTP (dev mode returns the code in the response)
curl -X POST localhost:4000/api/auth/otp/request -H "Content-Type: application/json" \
  -d '{"phone":"+919999999999"}'

# 2. Verify OTP -> get accessToken
curl -X POST localhost:4000/api/auth/otp/verify -H "Content-Type: application/json" \
  -d '{"phone":"+919999999999","code":"000000","deviceId":"device-1"}'

# 3. Create a vendor (requires an ADMIN user — promote one via Prisma Studio: npx prisma studio)

# 4. Request a pre-signed upload URL (S3 or Local Mock uploader fallback)
curl -X POST localhost:4000/api/videos/presigned-url \
  -H "Authorization: Bearer <accessToken>" \
  -H "Content-Type: application/json" \
  -d '{"vendorId":"<vendor-id>","category":"Kitchen","durationSeconds":1800,"fileSize":1048576,"deviceId":"device-1"}'
# This returns: { "videoId": "<video-uuid>", "uploadUrl": "<upload-url>", "key": "<s3-key>" }

# 5. PUT raw binary file data to the returned uploadUrl
curl -X PUT "<upload-url>" \
  -H "Content-Type: video/mp4" \
  --data-binary "@sample.mp4"

# 6. Confirm upload completion with backend (verifies S3 object or mock file presence)
curl -X POST localhost:4000/api/videos/<video-uuid>/confirm \
  -H "Authorization: Bearer <accessToken>" \
  -H "Content-Type: application/json" \
  -d '{}'
```

## Local Mock S3 Mode (Zero-Config Testing)

If `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` are empty in your `.env`, the backend automatically launches in **Mock S3 Mode**:
- `POST /videos/presigned-url` returns a local mock upload URL: `http://localhost:4000/api/videos/mock-upload?key=...`
- The client PUTs file bytes to it, which are written to `backend/uploads/videos/...`
- `POST /videos/:id/confirm` checks local file presence.
- Media URLs dynamically resolve to a local mock download endpoint.

To use real AWS S3, simply fill in the AWS environment variables in `.env` and restart the backend.

