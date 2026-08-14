import { prisma } from "../config/prisma";
import { env } from "../config/env";
import { signAccessToken, signRefreshToken, verifyRefreshToken } from "../utils/jwt";
import { AppError } from "../middleware/errorHandler";

// In-memory OTP store for the MVP slice. Swap for Redis with a TTL
// before production so OTPs survive restarts and work across instances.
const otpStore = new Map<string, { code: string; expiresAt: number }>();

function generateOtp(): string {
  return Math.floor(100000 + Math.random() * 900000).toString();
}

export async function requestOtp(phone: string): Promise<{ devCode?: string }> {
  const code = generateOtp();
  otpStore.set(phone, { code, expiresAt: Date.now() + 5 * 60 * 1000 });

  // TODO: integrate a real SMS provider (e.g. Twilio, MSG91) here.
  console.log(`[OTP] ${phone} -> ${code}`);

  return env.otpDevBypass ? { devCode: code } : {};
}

export async function verifyOtpAndLogin(
  phone: string,
  code: string,
  deviceId: string | undefined
) {
  const entry = otpStore.get(phone);
  const bypassOk = env.otpDevBypass && code === "000000";

  if (!bypassOk) {
    if (!entry) throw new AppError("OTP not requested or already used", 400);
    if (entry.expiresAt < Date.now()) throw new AppError("OTP expired", 400);
    if (entry.code !== code) throw new AppError("Incorrect OTP", 400);
  }
  otpStore.delete(phone);

  let user = await prisma.user.findUnique({ where: { phone } });
  if (!user) {
    user = await prisma.user.create({ data: { phone, deviceId, role: "CANDIDATE" } });
  } else if (deviceId && user.deviceId !== deviceId) {
    user = await prisma.user.update({ where: { id: user.id }, data: { deviceId } });
  }

  const accessToken = signAccessToken({ userId: user.id, role: user.role, vendorId: user.vendorId });
  const refreshToken = signRefreshToken(user.id);

  await prisma.refreshToken.create({
    data: {
      token: refreshToken,
      userId: user.id,
      expiresAt: new Date(Date.now() + 30 * 24 * 60 * 60 * 1000),
    },
  });

  return { user, accessToken, refreshToken };
}

export async function refreshAccessToken(refreshToken: string) {
  let payload;
  try {
    payload = verifyRefreshToken(refreshToken);
  } catch {
    throw new AppError("Invalid refresh token", 401);
  }

  const stored = await prisma.refreshToken.findUnique({ where: { token: refreshToken } });
  if (!stored || stored.expiresAt < new Date()) {
    throw new AppError("Refresh token expired or revoked", 401);
  }

  const user = await prisma.user.findUnique({ where: { id: payload.userId } });
  if (!user) throw new AppError("User not found", 404);

  const accessToken = signAccessToken({ userId: user.id, role: user.role, vendorId: user.vendorId });
  return { accessToken };
}
