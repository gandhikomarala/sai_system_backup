"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.requestOtp = requestOtp;
exports.verifyOtpAndLogin = verifyOtpAndLogin;
exports.refreshAccessToken = refreshAccessToken;
const prisma_1 = require("../config/prisma");
const env_1 = require("../config/env");
const jwt_1 = require("../utils/jwt");
const errorHandler_1 = require("../middleware/errorHandler");
// In-memory OTP store for the MVP slice. Swap for Redis with a TTL
// before production so OTPs survive restarts and work across instances.
const otpStore = new Map();
function generateOtp() {
    return Math.floor(100000 + Math.random() * 900000).toString();
}
async function requestOtp(phone) {
    const code = generateOtp();
    otpStore.set(phone, { code, expiresAt: Date.now() + 5 * 60 * 1000 });
    // TODO: integrate a real SMS provider (e.g. Twilio, MSG91) here.
    console.log(`[OTP] ${phone} -> ${code}`);
    return env_1.env.otpDevBypass ? { devCode: code } : {};
}
async function verifyOtpAndLogin(phone, code, deviceId) {
    const entry = otpStore.get(phone);
    const bypassOk = env_1.env.otpDevBypass && code === "000000";
    if (!bypassOk) {
        if (!entry)
            throw new errorHandler_1.AppError("OTP not requested or already used", 400);
        if (entry.expiresAt < Date.now())
            throw new errorHandler_1.AppError("OTP expired", 400);
        if (entry.code !== code)
            throw new errorHandler_1.AppError("Incorrect OTP", 400);
    }
    otpStore.delete(phone);
    let user = await prisma_1.prisma.user.findUnique({ where: { phone } });
    if (!user) {
        user = await prisma_1.prisma.user.create({ data: { phone, deviceId, role: "CANDIDATE" } });
    }
    else if (deviceId && user.deviceId !== deviceId) {
        user = await prisma_1.prisma.user.update({ where: { id: user.id }, data: { deviceId } });
    }
    const accessToken = (0, jwt_1.signAccessToken)({ userId: user.id, role: user.role, vendorId: user.vendorId });
    const refreshToken = (0, jwt_1.signRefreshToken)(user.id);
    await prisma_1.prisma.refreshToken.create({
        data: {
            token: refreshToken,
            userId: user.id,
            expiresAt: new Date(Date.now() + 30 * 24 * 60 * 60 * 1000),
        },
    });
    return { user, accessToken, refreshToken };
}
async function refreshAccessToken(refreshToken) {
    let payload;
    try {
        payload = (0, jwt_1.verifyRefreshToken)(refreshToken);
    }
    catch {
        throw new errorHandler_1.AppError("Invalid refresh token", 401);
    }
    const stored = await prisma_1.prisma.refreshToken.findUnique({ where: { token: refreshToken } });
    if (!stored || stored.expiresAt < new Date()) {
        throw new errorHandler_1.AppError("Refresh token expired or revoked", 401);
    }
    const user = await prisma_1.prisma.user.findUnique({ where: { id: payload.userId } });
    if (!user)
        throw new errorHandler_1.AppError("User not found", 404);
    const accessToken = (0, jwt_1.signAccessToken)({ userId: user.id, role: user.role, vendorId: user.vendorId });
    return { accessToken };
}
//# sourceMappingURL=auth.service.js.map