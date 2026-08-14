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
Object.defineProperty(exports, "__esModule", { value: true });
exports.requestOtp = requestOtp;
exports.verifyOtp = verifyOtp;
exports.refresh = refresh;
const zod_1 = require("zod");
const authService = __importStar(require("../services/auth.service"));
const requestOtpSchema = zod_1.z.object({
    phone: zod_1.z.string().min(8).max(15),
});
const verifyOtpSchema = zod_1.z.object({
    phone: zod_1.z.string().min(8).max(15),
    code: zod_1.z.string().length(6),
    deviceId: zod_1.z.string().optional(),
});
const refreshSchema = zod_1.z.object({
    refreshToken: zod_1.z.string(),
});
async function requestOtp(req, res, next) {
    try {
        const { phone } = requestOtpSchema.parse(req.body);
        const result = await authService.requestOtp(phone);
        res.json({ message: "OTP sent", ...result });
    }
    catch (err) {
        next(err);
    }
}
async function verifyOtp(req, res, next) {
    try {
        const { phone, code, deviceId } = verifyOtpSchema.parse(req.body);
        const { user, accessToken, refreshToken } = await authService.verifyOtpAndLogin(phone, code, deviceId);
        res.json({
            user: { id: user.id, phone: user.phone, role: user.role, vendorId: user.vendorId },
            accessToken,
            refreshToken,
        });
    }
    catch (err) {
        next(err);
    }
}
async function refresh(req, res, next) {
    try {
        const { refreshToken } = refreshSchema.parse(req.body);
        const result = await authService.refreshAccessToken(refreshToken);
        res.json(result);
    }
    catch (err) {
        next(err);
    }
}
//# sourceMappingURL=auth.controller.js.map