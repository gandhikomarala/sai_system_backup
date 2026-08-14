import { Request, Response, NextFunction } from "express";
import { z } from "zod";
import fs from "fs";
import path from "path";
import { AuthedRequest } from "../middleware/auth";
import * as videoService from "../services/video.service";
import { AppError } from "../middleware/errorHandler";
import { buildS3Key, generatePresignedUploadUrl, checkS3ObjectExists, isAwsConfigured } from "../config/s3";
import { getMockFilePath, checkMockFileExists } from "../services/upload.service";
import { env } from "../config/env";
import { prisma } from "../config/prisma";
import { v4 as uuidv4 } from "uuid";

const uploadMetaSchema = z.object({
  vendorId: z.string().uuid(),
  category: z.enum(["Kitchen", "Bedroom", "Bathroom", "Garden", "Office", "Others"]),
  durationSeconds: z.coerce.number().int().positive(),
  fileSize: z.coerce.number().int().positive(),
  deviceId: z.string().optional(),
  latitude: z.coerce.number().optional(),
  longitude: z.coerce.number().optional(),
  contentType: z.string().optional(),
});

export async function requestPresignedUrl(req: AuthedRequest, res: Response, next: NextFunction) {
  try {
    const meta = uploadMetaSchema.parse(req.body);
    const candidateId = req.user!.userId;

    // Check if the vendor exists
    const vendor = await prisma.vendor.findUnique({ where: { id: meta.vendorId } });
    if (!vendor) {
      throw new AppError("Vendor not found", 404);
    }

    // Run service-level checks (like duplicate detection) before issuing the URL
    // We pass a dummy fileUrl which we'll update immediately
    const videoId = uuidv4();
    const s3Key = buildS3Key(meta.vendorId, candidateId, videoId);

    // Call service-level creator to run duplicate detection guards & insert the pending record
    const video = await videoService.createVideo({
      candidateId,
      vendorId: meta.vendorId,
      category: meta.category,
      durationSeconds: meta.durationSeconds,
      fileUrl: s3Key, // Store the S3 Key as fileUrl in the database
      fileSize: meta.fileSize,
      deviceId: meta.deviceId,
      latitude: meta.latitude,
      longitude: meta.longitude,
    });

    let uploadUrl = "";
    if (isAwsConfigured()) {
      const contentType = meta.contentType || "video/mp4";
      const result = await generatePresignedUploadUrl(s3Key, contentType, 3600);
      uploadUrl = result.url;
    } else {
      // Local Mock S3 URL fallback
      uploadUrl = `http://localhost:${env.port}/api/videos/mock-upload?key=${encodeURIComponent(s3Key)}`;
    }

    res.status(201).json({
      videoId: video.id,
      uploadUrl,
      key: s3Key,
    });
  } catch (err) {
    next(err);
  }
}

const confirmSchema = z.object({
  checksum: z.string().optional(),
});

export async function confirmUpload(req: AuthedRequest, res: Response, next: NextFunction) {
  try {
    const { videoId } = req.params;
    const { checksum } = confirmSchema.parse(req.body);

    const video = await prisma.video.findUnique({ where: { id: videoId } });
    if (!video) {
      throw new AppError("Video not found", 404);
    }

    // Access control: only the candidate who requested the upload (or admin) can confirm it
    if (req.user!.role === "CANDIDATE" && video.candidateId !== req.user!.userId) {
      throw new AppError("Forbidden: You are not authorized to confirm this video", 403);
    }

    // Verify file presence
    let exists = false;
    if (isAwsConfigured()) {
      exists = await checkS3ObjectExists(video.fileUrl);
    } else {
      exists = checkMockFileExists(video.fileUrl);
    }

    if (!exists) {
      throw new AppError("Upload verification failed: file is missing from storage", 400);
    }

    // Update database record (keep status as PENDING, wait for QC review)
    const updated = await prisma.video.update({
      where: { id: videoId },
      data: {
        checksum: checksum || video.checksum,
      },
    });

    res.json({
      ...updated,
      fileUrl: await videoService.resolveVideoUrl(updated.fileUrl),
    });
  } catch (err) {
    next(err);
  }
}

export async function listVideos(req: AuthedRequest, res: Response, next: NextFunction) {
  try {
    const listQuerySchema = z.object({
      vendorId: z.string().uuid().optional(),
      status: z.enum(["PENDING", "APPROVED", "REJECTED"]).optional(),
      category: z.string().optional(),
    });
    const filters = listQuerySchema.parse(req.query);
    res.json(await videoService.listVideos(filters));
  } catch (err) {
    next(err);
  }
}

export async function reviewVideo(req: AuthedRequest, res: Response, next: NextFunction) {
  try {
    const reviewSchema = z.object({
      status: z.enum(["APPROVED", "REJECTED"]),
      rejectionReason: z.string().optional(),
    });
    const { status, rejectionReason } = reviewSchema.parse(req.body);
    const video = await videoService.reviewVideo(req.params.videoId, status, rejectionReason);
    res.json(video);
  } catch (err) {
    next(err);
  }
}

// ────────────────────────────────────────────────────────────────
// Local S3 emulation request handlers
// ────────────────────────────────────────────────────────────────

export async function mockUpload(req: Request, res: Response, next: NextFunction) {
  try {
    const key = req.query.key as string;
    if (!key) throw new AppError("Missing object key query parameter", 400);

    const filePath = getMockFilePath(key);
    const dir = path.dirname(filePath);

    if (!fs.existsSync(dir)) {
      fs.mkdirSync(dir, { recursive: true });
    }

    const writeStream = fs.createWriteStream(filePath);
    req.pipe(writeStream);

    writeStream.on("finish", () => {
      res.sendStatus(200);
    });

    writeStream.on("error", (err) => {
      next(err);
    });

    req.on("error", (err) => {
      writeStream.close();
      next(err);
    });
  } catch (err) {
    next(err);
  }
}

export async function mockDownload(req: Request, res: Response, next: NextFunction) {
  try {
    const key = req.query.key as string;
    if (!key) throw new AppError("Missing object key query parameter", 400);

    const filePath = getMockFilePath(key);
    if (!fs.existsSync(filePath)) {
      throw new AppError("Object not found in local storage", 404);
    }

    res.sendFile(filePath);
  } catch (err) {
    next(err);
  }
}
