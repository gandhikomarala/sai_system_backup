import dotenv from "dotenv";
dotenv.config();

function required(name: string, fallback?: string): string {
  const value = process.env[name] ?? fallback;
  if (value === undefined) {
    throw new Error(`Missing required env var: ${name}`);
  }
  return value;
}

export const env = {
  port: parseInt(process.env.PORT ?? "4000", 10),
  databaseUrl: required("DATABASE_URL"),

  jwtAccessSecret: required("JWT_ACCESS_SECRET"),
  jwtRefreshSecret: required("JWT_REFRESH_SECRET"),
  jwtAccessExpiresIn: process.env.JWT_ACCESS_EXPIRES_IN ?? "15m",
  jwtRefreshExpiresIn: process.env.JWT_REFRESH_EXPIRES_IN ?? "30d",

  otpDevBypass: process.env.OTP_DEV_BYPASS === "true",

  // -- S3 Configuration --
  // AWS region - keep the same as EC2 / RDS (e.g. ap-south-1 for Mumbai)
  awsRegion: process.env.AWS_REGION ?? "ap-south-1",

  // S3 bucket name - must be globally unique (e.g. video-platform-prod-storage)
  awsS3Bucket: process.env.AWS_S3_BUCKET ?? "video-platform-dev-storage",

  // AWS credentials (fall back to IAM role / ~/.aws/credentials)
  awsAccessKeyId: process.env.AWS_ACCESS_KEY_ID,
  awsSecretAccessKey: process.env.AWS_SECRET_ACCESS_KEY,

  // -- CloudFront Configuration --
  // CloudFront domain for serving videos (optional but recommended)
  cloudFrontDomain: process.env.CLOUDFRONT_DOMAIN,

  // CloudFront signing key pair ID & private key (for signed URLs)
  cloudFrontKeyPairId: process.env.CLOUDFRONT_KEY_PAIR_ID,
  cloudFrontPrivateKey: process.env.CLOUDFRONT_PRIVATE_KEY,

  // -- Upload Limits --
  // Maximum file size in bytes (default: 5 GB)
  maxUploadSizeBytes: parseInt(process.env.MAX_UPLOAD_SIZE_BYTES ?? "5368709120", 10),

  // Maximum video duration in seconds (default: 30 minutes)
  maxDurationSeconds: parseInt(process.env.MAX_DURATION_SECONDS ?? "1800", 10),
};
