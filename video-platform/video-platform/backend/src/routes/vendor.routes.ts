import { Router } from "express";
import * as vendorController from "../controllers/vendor.controller";
import { requireAuth, requireRole } from "../middleware/auth";

const router = Router();

router.post("/", requireAuth, requireRole("ADMIN"), vendorController.createVendor);
router.get("/", requireAuth, requireRole("ADMIN"), vendorController.listVendors);
router.get(
  "/:vendorId/summary",
  requireAuth,
  requireRole("ADMIN", "VENDOR"),
  vendorController.getVendorSummary
);

export default router;
