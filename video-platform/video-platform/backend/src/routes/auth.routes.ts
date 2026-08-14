import { Router } from "express";
import rateLimit from "express-rate-limit";
import * as authController from "../controllers/auth.controller";

const router = Router();

// Throttle OTP requests to slow down abuse/enumeration.
const otpLimiter = rateLimit({ windowMs: 60 * 1000, max: 5 });

router.post("/otp/request", otpLimiter, authController.requestOtp);
router.post("/otp/verify", otpLimiter, authController.verifyOtp);
router.post("/refresh", authController.refresh);

export default router;
