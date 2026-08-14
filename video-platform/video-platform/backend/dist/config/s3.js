"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.checkS3ObjectExists = checkS3ObjectExists;
exports.isAwsConfigured = isAwsConfigured;
exports.getS3Client = getS3Client;
exports.buildS3Key = buildS3Key;
exports.buildThumbnailKey = buildThumbnailKey;
exports.generatePresignedUploadUrl = generatePresignedUploadUrl;
exports.generatePresignedDownloadUrl = generatePresignedDownloadUrl;
exports.deleteS3Object = deleteS3Object;
exports.initiateMultipartUpload = initiateMultipartUpload;
exports.generatePresignedPartUploadUrl = generatePresignedPartUploadUrl;
exports.completeMultipartUpload = completeMultipartUpload;
exports.abortMultipartUpload = abortMultipartUpload;
const client_s3_1 = require("@aws-sdk/client-s3");
const s3_request_presigner_1 = require("@aws-sdk/s3-request-presigner");
const env_1 = require("./env");
async function checkS3ObjectExists(key) {
    const s3 = getS3Client();
    try {
        await s3.send(new client_s3_1.HeadObjectCommand({
            Bucket: env_1.env.awsS3Bucket,
            Key: key,
        }));
        return true;
    }
    catch (error) {
        if (error.name === "NotFound" || error.$metadata?.httpStatusCode === 404) {
            return false;
        }
        throw error;
    }
}
function isAwsConfigured() {
    const keyId = process.env.AWS_ACCESS_KEY_ID;
    const secretKey = process.env.AWS_SECRET_ACCESS_KEY;
    return !!(keyId && keyId.trim() !== "" && secretKey && secretKey.trim() !== "");
}
/**
 * Singleton S3 client — reuse across the entire application.
 * Uses the standard AWS credential chain if no keys are provided, or explicit keys if set.
 */
let _s3;
function getS3Client() {
    if (!_s3) {
        const config = {
            region: env_1.env.awsRegion,
        };
        if (isAwsConfigured()) {
            config.credentials = {
                accessKeyId: process.env.AWS_ACCESS_KEY_ID.trim(),
                secretAccessKey: process.env.AWS_SECRET_ACCESS_KEY.trim(),
            };
        }
        _s3 = new client_s3_1.S3Client(config);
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
function buildS3Key(vendorId, candidateId, uuid) {
    return `videos/${vendorId}/${candidateId}/${uuid}.mp4`;
}
/**
 * Build the thumbnail key for a given video S3 key.
 *   videos/{vendorId}/{candidateId}/thumbnails/{uuid}.jpg
 */
function buildThumbnailKey(vendorId, candidateId, uuid) {
    return `videos/${vendorId}/${candidateId}/thumbnails/${uuid}.jpg`;
}
// ────────────────────────────────────────────────────────────────
// Pre-signed URL generators
// ────────────────────────────────────────────────────────────────
/**
 * Generate a pre-signed PUT URL so the Flutter app can upload directly to S3.
 * Expires in `expiresInSeconds` (default: 1 hour — enough for large videos).
 */
async function generatePresignedUploadUrl(key, contentType, expiresInSeconds = 3600, metadata) {
    const s3 = getS3Client();
    const command = new client_s3_1.PutObjectCommand({
        Bucket: env_1.env.awsS3Bucket,
        Key: key,
        ContentType: contentType,
        Metadata: metadata,
    });
    const url = await (0, s3_request_presigner_1.getSignedUrl)(s3, command, { expiresIn: expiresInSeconds });
    return { url, key };
}
/**
 * Generate a pre-signed GET URL for secure playback / download.
 * In production, you'd typically serve through CloudFront with signed URLs,
 * but this provides a direct S3 fallback.
 */
async function generatePresignedDownloadUrl(key, expiresInSeconds = 86400) {
    const s3 = getS3Client();
    const command = new client_s3_1.GetObjectCommand({
        Bucket: env_1.env.awsS3Bucket,
        Key: key,
    });
    return (0, s3_request_presigner_1.getSignedUrl)(s3, command, { expiresIn: expiresInSeconds });
}
/**
 * Delete an object from S3.
 */
async function deleteS3Object(key) {
    const s3 = getS3Client();
    await s3.send(new client_s3_1.DeleteObjectCommand({
        Bucket: env_1.env.awsS3Bucket,
        Key: key,
    }));
}
// ────────────────────────────────────────────────────────────────
// Multipart upload helpers (for very large files > 100MB)
// ────────────────────────────────────────────────────────────────
const client_s3_2 = require("@aws-sdk/client-s3");
/**
 * Initiate a multipart upload and return the UploadId.
 * The Flutter app uses this for resumable uploads of large videos.
 */
async function initiateMultipartUpload(key, contentType, metadata) {
    const s3 = getS3Client();
    const command = new client_s3_2.CreateMultipartUploadCommand({
        Bucket: env_1.env.awsS3Bucket,
        Key: key,
        ContentType: contentType,
        Metadata: metadata,
    });
    const result = await s3.send(command);
    return result.UploadId;
}
/**
 * Generate a pre-signed URL for a specific part in a multipart upload.
 */
async function generatePresignedPartUploadUrl(key, uploadId, partNumber, expiresInSeconds = 3600) {
    const s3 = getS3Client();
    const command = new client_s3_2.UploadPartCommand({
        Bucket: env_1.env.awsS3Bucket,
        Key: key,
        UploadId: uploadId,
        PartNumber: partNumber,
    });
    return (0, s3_request_presigner_1.getSignedUrl)(s3, command, { expiresIn: expiresInSeconds });
}
/**
 * Complete a multipart upload by assembling the uploaded parts.
 */
async function completeMultipartUpload(key, uploadId, parts) {
    const s3 = getS3Client();
    const command = new client_s3_2.CompleteMultipartUploadCommand({
        Bucket: env_1.env.awsS3Bucket,
        Key: key,
        UploadId: uploadId,
        MultipartUpload: { Parts: parts },
    });
    await s3.send(command);
}
/**
 * Abort a multipart upload (cleanup on failure / cancel).
 */
async function abortMultipartUpload(key, uploadId) {
    const s3 = getS3Client();
    const command = new client_s3_2.AbortMultipartUploadCommand({
        Bucket: env_1.env.awsS3Bucket,
        Key: key,
        UploadId: uploadId,
    });
    await s3.send(command);
}
//# sourceMappingURL=s3.js.map