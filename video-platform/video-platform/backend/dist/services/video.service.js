"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.resolveVideoUrl = resolveVideoUrl;
exports.createVideo = createVideo;
exports.listVideos = listVideos;
exports.reviewVideo = reviewVideo;
const prisma_1 = require("../config/prisma");
const errorHandler_1 = require("../middleware/errorHandler");
const s3_1 = require("../config/s3");
const env_1 = require("../config/env");
const ALLOWED_CATEGORIES = ["Kitchen", "Bedroom", "Bathroom", "Garden", "Office", "Others"];
async function resolveVideoUrl(key) {
    if ((0, s3_1.isAwsConfigured)()) {
        return (0, s3_1.generatePresignedDownloadUrl)(key);
    }
    else {
        return `http://localhost:${env_1.env.port}/api/videos/mock-download?key=${encodeURIComponent(key)}`;
    }
}
async function createVideo(input) {
    if (!ALLOWED_CATEGORIES.includes(input.category)) {
        throw new errorHandler_1.AppError(`Invalid category. Must be one of: ${ALLOWED_CATEGORIES.join(", ")}`, 422);
    }
    if (input.durationSeconds <= 0) {
        throw new errorHandler_1.AppError("Invalid video duration", 422);
    }
    // Duplicate-upload guard: same candidate + duration + file size within a short
    // window is very likely a retried/duplicate submission of the same recording.
    const recentDuplicate = await prisma_1.prisma.video.findFirst({
        where: {
            candidateId: input.candidateId,
            durationSeconds: input.durationSeconds,
            fileSize: input.fileSize,
            createdAt: { gte: new Date(Date.now() - 10 * 60 * 1000) },
        },
    });
    if (recentDuplicate) {
        throw new errorHandler_1.AppError("Duplicate upload detected for this recording", 409);
    }
    return prisma_1.prisma.video.create({ data: input });
}
async function listVideos(filters) {
    const videos = await prisma_1.prisma.video.findMany({
        where: {
            vendorId: filters.vendorId,
            status: filters.status,
            category: filters.category,
        },
        orderBy: { createdAt: "desc" },
        include: { candidate: { select: { id: true, phone: true } } },
    });
    return Promise.all(videos.map(async (v) => ({
        ...v,
        fileUrl: await resolveVideoUrl(v.fileUrl),
    })));
}
async function reviewVideo(videoId, status, rejectionReason) {
    const video = await prisma_1.prisma.video.findUnique({ where: { id: videoId } });
    if (!video)
        throw new errorHandler_1.AppError("Video not found", 404);
    if (status === "REJECTED" && !rejectionReason) {
        throw new errorHandler_1.AppError("Rejection reason is required when rejecting a video", 422);
    }
    const updated = await prisma_1.prisma.video.update({
        where: { id: videoId },
        data: { status, rejectionReason: status === "REJECTED" ? rejectionReason : null },
    });
    return {
        ...updated,
        fileUrl: await resolveVideoUrl(updated.fileUrl),
    };
}
//# sourceMappingURL=video.service.js.map