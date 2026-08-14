# S3 Bucket Design Implementation - Progress Tracker

## Phase 1: S3 Infrastructure ✅
- [x] Create `infra/s3-bucket.yml` - CloudFormation for S3 bucket with all settings
- [x] Create `infra/iam-policy.json` - IAM policy for backend
- [x] Create `infra/cloudfront.yml` - CloudFront distribution with OAC

## Phase 2: Backend S3 Client & Upload Service ✅
- [x] Backend `src/config/s3.ts` - S3 client singleton (pre-signed URLs, multipart, etc.)
- [x] Backend `src/config/env.ts` - Add new env vars (S3, CloudFront, upload limits)
- [x] Backend `src/services/upload.service.ts` - Mock file path helpers

## Phase 3: Backend API Updates ✅
- [x] Backend `src/controllers/video.controller.ts` - Add presigned URL + confirm endpoints
- [x] Backend `src/routes/video.routes.ts` - Add new routes
- [x] Backend `src/services/video.service.ts` - Update for S3 key structure
- [x] Backend `src/index.ts` - Remove local static serving

## Phase 4: Mobile App Updates
- [ ] `mobile/lib/core/constants.dart` - Add new constants
- [ ] `mobile/lib/features/upload/upload_service.dart` - Pre-signed URL flow
- [ ] `mobile/lib/features/upload/upload_queue.dart` - Updated flow

## Phase 5: Environment & Docs
- [ ] Create `backend/.env.example` - Updated env docs
- [ ] Update `backend/README.md` - S3 setup instructions
