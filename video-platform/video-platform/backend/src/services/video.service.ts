import { prisma } from "../config/prisma";
import { AppError } from "../middleware/errorHandler";
import { generatePresignedDownloadUrl, isAwsConfigured } from "../config/s3";
import { env } from "../config/env";

export interface CreateVideoInput {
  candidateId: string;
  vendorId: string;
  category: string;
  durationSeconds: number;
  fileUrl: string;
  fileSize: number;
  checksum?: string;
  deviceId?: string;
  latitude?: number;
  longitude?: number;
}

const ALLOWED_CATEGORIES = ["Kitchen", "Bedroom", "Bathroom", "Garden", "Office", "Others"];

export async function resolveVideoUrl(key: string): Promise<string> {
  if (isAwsConfigured()) {
    return generatePresignedDownloadUrl(key);
  } else {
    return `http://localhost:${env.port}/api/videos/mock-download?key=${encodeURIComponent(key)}`;
  }
}

export async function createVideo(input: CreateVideoInput) {
  if (!ALLOWED_CATEGORIES.includes(input.category)) {
    throw new AppError(`Invalid category. Must be one of: ${ALLOWED_CATEGORIES.join(", ")}`, 422);
  }
  if (input.durationSeconds <= 0) {
    throw new AppError("Invalid video duration", 422);
  }

  // Duplicate-upload guard: same candidate + duration + file size within a short
  // window is very likely a retried/duplicate submission of the same recording.
  const recentDuplicate = await prisma.video.findFirst({
    where: {
      candidateId: input.candidateId,
      durationSeconds: input.durationSeconds,
      fileSize: input.fileSize,
      createdAt: { gte: new Date(Date.now() - 10 * 60 * 1000) },
    },
  });
  if (recentDuplicate) {
    throw new AppError("Duplicate upload detected for this recording", 409);
  }

  return prisma.video.create({ data: input });
}

export async function listVideos(filters: { vendorId?: string; status?: string; category?: string }) {
  const videos = await prisma.video.findMany({
    where: {
      vendorId: filters.vendorId,
      status: filters.status as any,
      category: filters.category,
    },
    orderBy: { createdAt: "desc" },
    include: { candidate: { select: { id: true, phone: true } } },
  });

  return Promise.all(
    videos.map(async (v) => ({
      ...v,
      fileUrl: await resolveVideoUrl(v.fileUrl),
    }))
  );
}

export async function reviewVideo(videoId: string, status: "APPROVED" | "REJECTED", rejectionReason?: string) {
  const video = await prisma.video.findUnique({ where: { id: videoId } });
  if (!video) throw new AppError("Video not found", 404);

  if (status === "REJECTED" && !rejectionReason) {
    throw new AppError("Rejection reason is required when rejecting a video", 422);
  }

  const updated = await prisma.video.update({
    where: { id: videoId },
    data: { status, rejectionReason: status === "REJECTED" ? rejectionReason : null },
  });

  return {
    ...updated,
    fileUrl: await resolveVideoUrl(updated.fileUrl),
  };
}

