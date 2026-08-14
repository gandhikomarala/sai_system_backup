"use strict";
var __createBinding = (this && this.__createBinding) || (Object.create ? (function(o, m, k, k2) {
    if (k2 === undefined) k2 = k;
    var desc = Object.getOwnPropertyDescriptor(m, k);
    if (!desc || ("get" in desc ? !m.__esModule : desc.writable || desc.configurable)) {
      desc = { enumerable: true, get: function() { return m[k]; } };
    }
    Object.defineProperty(o, k2, desc);
}) : (function(o, m, k, k2) {
    if (k2 === undefined) k2 = k;
    o[k2] = m[k];
}));
var __setModuleDefault = (this && this.__setModuleDefault) || (Object.create ? (function(o, v) {
    Object.defineProperty(o, "default", { enumerable: true, value: v });
}) : function(o, v) {
    o["default"] = v;
});
var __importStar = (this && this.__importStar) || (function () {
    var ownKeys = function(o) {
        ownKeys = Object.getOwnPropertyNames || function (o) {
            var ar = [];
            for (var k in o) if (Object.prototype.hasOwnProperty.call(o, k)) ar[ar.length] = k;
            return ar;
        };
        return ownKeys(o);
    };
    return function (mod) {
        if (mod && mod.__esModule) return mod;
        var result = {};
        if (mod != null) for (var k = ownKeys(mod), i = 0; i < k.length; i++) if (k[i] !== "default") __createBinding(result, mod, k[i]);
        __setModuleDefault(result, mod);
        return result;
    };
})();
var __importDefault = (this && this.__importDefault) || function (mod) {
    return (mod && mod.__esModule) ? mod : { "default": mod };
};
Object.defineProperty(exports, "__esModule", { value: true });
exports.requestPresignedUrl = requestPresignedUrl;
exports.confirmUpload = confirmUpload;
exports.listVideos = listVideos;
exports.reviewVideo = reviewVideo;
exports.mockUpload = mockUpload;
exports.mockDownload = mockDownload;
const zod_1 = require("zod");
const fs_1 = __importDefault(require("fs"));
const path_1 = __importDefault(require("path"));
const videoService = __importStar(require("../services/video.service"));
const errorHandler_1 = require("../middleware/errorHandler");
const s3_1 = require("../config/s3");
const upload_service_1 = require("../services/upload.service");
const env_1 = require("../config/env");
const prisma_1 = require("../config/prisma");
const uuid_1 = require("uuid");
const uploadMetaSchema = zod_1.z.object({
    vendorId: zod_1.z.string().uuid(),
    category: zod_1.z.enum(["Kitchen", "Bedroom", "Bathroom", "Garden", "Office", "Others"]),
    durationSeconds: zod_1.z.coerce.number().int().positive(),
    fileSize: zod_1.z.coerce.number().int().positive(),
    deviceId: zod_1.z.string().optional(),
    latitude: zod_1.z.coerce.number().optional(),
    longitude: zod_1.z.coerce.number().optional(),
    contentType: zod_1.z.string().optional(),
});
async function requestPresignedUrl(req, res, next) {
    try {
        const meta = uploadMetaSchema.parse(req.body);
        const candidateId = req.user.userId;
        // Check if the vendor exists
        const vendor = await prisma_1.prisma.vendor.findUnique({ where: { id: meta.vendorId } });
        if (!vendor) {
            throw new errorHandler_1.AppError("Vendor not found", 404);
        }
        // Run service-level checks (like duplicate detection) before issuing the URL
        // We pass a dummy fileUrl which we'll update immediately
        const videoId = (0, uuid_1.v4)();
        const s3Key = (0, s3_1.buildS3Key)(meta.vendorId, candidateId, videoId);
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
        if ((0, s3_1.isAwsConfigured)()) {
            const contentType = meta.contentType || "video/mp4";
            const result = await (0, s3_1.generatePresignedUploadUrl)(s3Key, contentType, 3600);
            uploadUrl = result.url;
        }
        else {
            // Local Mock S3 URL fallback
            uploadUrl = `http://localhost:${env_1.env.port}/api/videos/mock-upload?key=${encodeURIComponent(s3Key)}`;
        }
        res.status(201).json({
            videoId: video.id,
            uploadUrl,
            key: s3Key,
        });
    }
    catch (err) {
        next(err);
    }
}
const confirmSchema = zod_1.z.object({
    checksum: zod_1.z.string().optional(),
});
async function confirmUpload(req, res, next) {
    try {
        const { videoId } = req.params;
        const { checksum } = confirmSchema.parse(req.body);
        const video = await prisma_1.prisma.video.findUnique({ where: { id: videoId } });
        if (!video) {
            throw new errorHandler_1.AppError("Video not found", 404);
        }
        // Access control: only the candidate who requested the upload (or admin) can confirm it
        if (req.user.role === "CANDIDATE" && video.candidateId !== req.user.userId) {
            throw new errorHandler_1.AppError("Forbidden: You are not authorized to confirm this video", 403);
        }
        // Verify file presence
        let exists = false;
        if ((0, s3_1.isAwsConfigured)()) {
            exists = await (0, s3_1.checkS3ObjectExists)(video.fileUrl);
        }
        else {
            exists = (0, upload_service_1.checkMockFileExists)(video.fileUrl);
        }
        if (!exists) {
            throw new errorHandler_1.AppError("Upload verification failed: file is missing from storage", 400);
        }
        // Update database record (keep status as PENDING, wait for QC review)
        const updated = await prisma_1.prisma.video.update({
            where: { id: videoId },
            data: {
                checksum: checksum || video.checksum,
            },
        });
        res.json({
            ...updated,
            fileUrl: await videoService.resolveVideoUrl(updated.fileUrl),
        });
    }
    catch (err) {
        next(err);
    }
}
async function listVideos(req, res, next) {
    try {
        const listQuerySchema = zod_1.z.object({
            vendorId: zod_1.z.string().uuid().optional(),
            status: zod_1.z.enum(["PENDING", "APPROVED", "REJECTED"]).optional(),
            category: zod_1.z.string().optional(),
        });
        const filters = listQuerySchema.parse(req.query);
        res.json(await videoService.listVideos(filters));
    }
    catch (err) {
        next(err);
    }
}
async function reviewVideo(req, res, next) {
    try {
        const reviewSchema = zod_1.z.object({
            status: zod_1.z.enum(["APPROVED", "REJECTED"]),
            rejectionReason: zod_1.z.string().optional(),
        });
        const { status, rejectionReason } = reviewSchema.parse(req.body);
        const video = await videoService.reviewVideo(req.params.videoId, status, rejectionReason);
        res.json(video);
    }
    catch (err) {
        next(err);
    }
}
// ────────────────────────────────────────────────────────────────
// Local S3 emulation request handlers
// ────────────────────────────────────────────────────────────────
async function mockUpload(req, res, next) {
    try {
        const key = req.query.key;
        if (!key)
            throw new errorHandler_1.AppError("Missing object key query parameter", 400);
        const filePath = (0, upload_service_1.getMockFilePath)(key);
        const dir = path_1.default.dirname(filePath);
        if (!fs_1.default.existsSync(dir)) {
            fs_1.default.mkdirSync(dir, { recursive: true });
        }
        const writeStream = fs_1.default.createWriteStream(filePath);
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
    }
    catch (err) {
        next(err);
    }
}
async function mockDownload(req, res, next) {
    try {
        const key = req.query.key;
        if (!key)
            throw new errorHandler_1.AppError("Missing object key query parameter", 400);
        const filePath = (0, upload_service_1.getMockFilePath)(key);
        if (!fs_1.default.existsSync(filePath)) {
            throw new errorHandler_1.AppError("Object not found in local storage", 404);
        }
        res.sendFile(filePath);
    }
    catch (err) {
        next(err);
    }
}
//# sourceMappingURL=video.controller.js.map