import { S3Client, GetObjectCommand, PutObjectCommand, DeleteObjectCommand, HeadObjectCommand } from "@aws-sdk/client-s3";
import { getSignedUrl } from "@aws-sdk/s3-request-presigner";
import { env } from "./env";

export async function checkS3ObjectExists(key: string): Promise<boolean> {
  const s3 = getS3Client();
  try {
    await s3.send(new HeadObjectCommand({
      Bucket: env.awsS3Bucket,
      Key: key,
    }));
    return true;
  } catch (error: any) {
    if (error.name === "NotFound" || error.$metadata?.httpStatusCode === 404) {
      return false;
    }
    throw error;
  }
}

export function isAwsConfigured(): boolean {
  const keyId = process.env.AWS_ACCESS_KEY_ID;
  const secretKey = process.env.AWS_SECRET_ACCESS_KEY;
  return !!(keyId && keyId.trim() !== "" && secretKey && secretKey.trim() !== "");
}

/**
 * Singleton S3 client — reuse across the entire application.
 * Uses the standard AWS credential chain if no keys are provided, or explicit keys if set.
 */
let _s3: S3Client;

export function getS3Client(): S3Client {
  if (!_s3) {
    const config: any = {
      region: env.awsRegion,
    };

    if (isAwsConfigured()) {
      config.credentials = {
        accessKeyId: process.env.AWS_ACCESS_KEY_ID!.trim(),
        secretAccessKey: process.env.AWS_SECRET_ACCESS_KEY!.trim(),
      };
    }

    _s3 = new S3Client(config);
  }
  return _s3;
}

// ────────────────────────────────────────────────────────────────
// S3 key helpers
// ────────────────────────────────────────────────────────────────

/**
 * Build the S3 object key following the recommended folder structure:
 *   videos/{vendorId}/{candidateId}/{uuid}.mp4
 *
 * @example
 *   buildS3Key("vendor-a1b2", "cand-c3d4", "e24bfa32-acde-4125-9d56")
 *   // => "videos/vendor-a1b2/cand-c3d4/e24bfa32-acde-4125-9d56.mp4"
 */
export function buildS3Key(vendorId: string, candidateId: string, uuid: string): string {
  return `videos/${vendorId}/${candidateId}/${uuid}.mp4`;
}

/**
 * Build the thumbnail key for a given video S3 key.
 *   videos/{vendorId}/{candidateId}/thumbnails/{uuid}.jpg
 */
export function buildThumbnailKey(vendorId: string, candidateId: string, uuid: string): string {
  return `videos/${vendorId}/${candidateId}/thumbnails/${uuid}.jpg`;
}

// ────────────────────────────────────────────────────────────────
// Pre-signed URL generators
// ────────────────────────────────────────────────────────────────

/**
 * Generate a pre-signed PUT URL so the Flutter app can upload directly to S3.
 * Expires in `expiresInSeconds` (default: 1 hour — enough for large videos).
 */
export async function generatePresignedUploadUrl(
  key: string,
  contentType: string,
  expiresInSeconds = 3600,
  metadata?: Record<string, string>,
): Promise<{ url: string; key: string }> {
  const s3 = getS3Client();

  const command = new PutObjectCommand({
    Bucket: env.awsS3Bucket,
    Key: key,
    ContentType: contentType,
    Metadata: metadata,
  });

  const url = await getSignedUrl(s3, command, { expiresIn: expiresInSeconds });

  return { url, key };
}

/**
 * Generate a pre-signed GET URL for secure playback / download.
 * In production, you'd typically serve through CloudFront with signed URLs,
 * but this provides a direct S3 fallback.
 */
export async function generatePresignedDownloadUrl(
  key: string,
  expiresInSeconds = 86400, // 24 hours
): Promise<string> {
  const s3 = getS3Client();

  const command = new GetObjectCommand({
    Bucket: env.awsS3Bucket,
    Key: key,
  });

  return getSignedUrl(s3, command, { expiresIn: expiresInSeconds });
}

/**
 * Delete an object from S3.
 */
export async function deleteS3Object(key: string): Promise<void> {
  const s3 = getS3Client();

  await s3.send(new DeleteObjectCommand({
    Bucket: env.awsS3Bucket,
    Key: key,
  }));
}

// ────────────────────────────────────────────────────────────────
// Multipart upload helpers (for very large files > 100MB)
// ────────────────────────────────────────────────────────────────

import {
  CreateMultipartUploadCommand,
  UploadPartCommand,
  CompleteMultipartUploadCommand,
  AbortMultipartUploadCommand,
} from "@aws-sdk/client-s3";

/**
 * Initiate a multipart upload and return the UploadId.
 * The Flutter app uses this for resumable uploads of large videos.
 */
export async function initiateMultipartUpload(
  key: string,
  contentType: string,
  metadata?: Record<string, string>,
): Promise<string> {
  const s3 = getS3Client();

  const command = new CreateMultipartUploadCommand({
    Bucket: env.awsS3Bucket,
    Key: key,
    ContentType: contentType,
    Metadata: metadata,
  });

  const result = await s3.send(command);
  return result.UploadId!;
}

/**
 * Generate a pre-signed URL for a specific part in a multipart upload.
 */
export async function generatePresignedPartUploadUrl(
  key: string,
  uploadId: string,
  partNumber: number,
  expiresInSeconds = 3600,
): Promise<string> {
  const s3 = getS3Client();

  const command = new UploadPartCommand({
    Bucket: env.awsS3Bucket,
    Key: key,
    UploadId: uploadId,
    PartNumber: partNumber,
  });

  return getSignedUrl(s3, command, { expiresIn: expiresInSeconds });
}

/**
 * Complete a multipart upload by assembling the uploaded parts.
 */
export async function completeMultipartUpload(
  key: string,
  uploadId: string,
  parts: { ETag: string; PartNumber: number }[],
): Promise<void> {
  const s3 = getS3Client();

  const command = new CompleteMultipartUploadCommand({
    Bucket: env.awsS3Bucket,
    Key: key,
    UploadId: uploadId,
    MultipartUpload: { Parts: parts },
  });

  await s3.send(command);
}

/**
 * Abort a multipart upload (cleanup on failure / cancel).
 */
export async function abortMultipartUpload(
  key: string,
  uploadId: string,
): Promise<void> {
  const s3 = getS3Client();

  const command = new AbortMultipartUploadCommand({
    Bucket: env.awsS3Bucket,
    Key: key,
    UploadId: uploadId,
  });

  await s3.send(command);
}

