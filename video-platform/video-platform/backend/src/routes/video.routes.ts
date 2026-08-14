import { Router } from "express";
import { requireAuth, requireRole } from "../middleware/auth";
import * as videoController from "../controllers/video.controller";

const router = Router();

// S3 Video upload pipeline routes
router.post("/presigned-url", requireAuth, videoController.requestPresignedUrl);
router.post("/:videoId/confirm", requireAuth, videoController.confirmUpload);

// Local S3 emulation routes for mock development
router.put("/mock-upload", videoController.mockUpload);
router.get("/mock-download", videoController.mockDownload);

router.get("/", requireAuth, requireRole("ADMIN", "VENDOR"), videoController.listVideos);
router.patch("/:videoId/review", requireAuth, requireRole("ADMIN"), videoController.reviewVideo);

export default router;
