import { prisma } from "../config/prisma";
import { AppError } from "../middleware/errorHandler";

async function nextVendorCode(): Promise<string> {
  const count = await prisma.vendor.count();
  return `VENDOR-${String(count + 1).padStart(3, "0")}`;
}

export async function createVendor(vendorName: string) {
  const vendorCode = await nextVendorCode();
  return prisma.vendor.create({ data: { vendorName, vendorCode } });
}

export async function listVendors() {
  return prisma.vendor.findMany({
    orderBy: { createdAt: "desc" },
    include: { _count: { select: { users: true, videos: true } } },
  });
}

export async function getVendorSummary(vendorId: string) {
  const vendor = await prisma.vendor.findUnique({ where: { id: vendorId } });
  if (!vendor) throw new AppError("Vendor not found", 404);

  const videos = await prisma.video.findMany({ where: { vendorId } });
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
