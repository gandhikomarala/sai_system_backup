"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.createVendor = createVendor;
exports.listVendors = listVendors;
exports.getVendorSummary = getVendorSummary;
const prisma_1 = require("../config/prisma");
const errorHandler_1 = require("../middleware/errorHandler");
async function nextVendorCode() {
    const count = await prisma_1.prisma.vendor.count();
    return `VENDOR-${String(count + 1).padStart(3, "0")}`;
}
async function createVendor(vendorName) {
    const vendorCode = await nextVendorCode();
    return prisma_1.prisma.vendor.create({ data: { vendorName, vendorCode } });
}
async function listVendors() {
    return prisma_1.prisma.vendor.findMany({
        orderBy: { createdAt: "desc" },
        include: { _count: { select: { users: true, videos: true } } },
    });
}
async function getVendorSummary(vendorId) {
    const vendor = await prisma_1.prisma.vendor.findUnique({ where: { id: vendorId } });
    if (!vendor)
        throw new errorHandler_1.AppError("Vendor not found", 404);
    const videos = await prisma_1.prisma.video.findMany({ where: { vendorId } });
    const approved = videos.filter((v) => v.status === "APPROVED");
    const totalApprovedSeconds = approved.reduce((sum, v) => sum + v.durationSeconds, 0);
    return {
        vendor,
        totalVideos: videos.length,
        approvedVideos: approved.length,
        rejectedVideos: videos.filter((v) => v.status === "REJECTED").length,
        pendingVideos: videos.filter((v) => v.status === "PENDING").length,
        totalApprovedHours: Number((totalApprovedSeconds / 3600).toFixed(2)),
    };
}
//# sourceMappingURL=vendor.service.js.map