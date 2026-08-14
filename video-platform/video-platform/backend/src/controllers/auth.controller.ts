import { Request, Response, NextFunction } from "express";
import { z } from "zod";
import * as authService from "../services/auth.service";

const requestOtpSchema = z.object({
  phone: z.string().min(8).max(15),
});

const verifyOtpSchema = z.object({
  phone: z.string().min(8).max(15),
  code: z.string().length(6),
  deviceId: z.string().optional(),
});

const refreshSchema = z.object({
  refreshToken: z.string(),
});

export async function requestOtp(req: Request, res: Response, next: NextFunction) {
  try {
    const { phone } = requestOtpSchema.parse(req.body);
    const result = await authService.requestOtp(phone);
    res.json({ message: "OTP sent", ...result });
  } catch (err) {
    next(err);
  }
}

export async function verifyOtp(req: Request, res: Response, next: NextFunction) {
  try {
    const { phone, code, deviceId } = verifyOtpSchema.parse(req.body);
    const { user, accessToken, refreshToken } = await authService.verifyOtpAndLogin(phone, code, deviceId);
    res.json({
      user: { id: user.id, phone: user.phone, role: user.role, vendorId: user.vendorId },
      accessToken,
      refreshToken,
    });
  } catch (err) {
    next(err);
  }
}

export async function refresh(req: Request, res: Response, next: NextFunction) {
  try {
    const { refreshToken } = refreshSchema.parse(req.body);
    const result = await authService.refreshAccessToken(refreshToken);
    res.json(result);
  } catch (err) {
    next(err);
  }
}
