import { Response, NextFunction } from "express";
import { z } from "zod";
import * as vendorService from "../services/vendor.service";
import { AuthedRequest } from "../middleware/auth";

const createVendorSchema = z.object({
  vendorName: z.string().min(2).max(120),
});

export async function createVendor(req: AuthedRequest, res: Response, next: NextFunction) {
  try {
    const { vendorName } = createVendorSchema.parse(req.body);
    const vendor = await vendorService.createVendor(vendorName);
    res.status(201).json(vendor);
  } catch (err) {
    next(err);
  }
}

export async function listVendors(req: AuthedRequest, res: Response, next: NextFunction) {
  try {
    res.json(await vendorService.listVendors());
  } catch (err) {
    next(err);
  }
}

export async function getVendorSummary(req: AuthedRequest, res: Response, next: NextFunction) {
  try {
    res.json(await vendorService.getVendorSummary(req.params.vendorId));
  } catch (err) {
    next(err);
  }
}
