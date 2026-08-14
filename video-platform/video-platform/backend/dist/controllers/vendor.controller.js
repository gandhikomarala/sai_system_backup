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
exports.createVendor = createVendor;
exports.listVendors = listVendors;
exports.getVendorSummary = getVendorSummary;
const zod_1 = require("zod");
const vendorService = __importStar(require("../services/vendor.service"));
const createVendorSchema = zod_1.z.object({
    vendorName: zod_1.z.string().min(2).max(120),
});
async function createVendor(req, res, next) {
    try {
        const { vendorName } = createVendorSchema.parse(req.body);
        const vendor = await vendorService.createVendor(vendorName);
        res.status(201).json(vendor);
    }
    catch (err) {
        next(err);
    }
}
async function listVendors(req, res, next) {
    try {
        res.json(await vendorService.listVendors());
    }
    catch (err) {
        next(err);
    }
}
async function getVendorSummary(req, res, next) {
    try {
        res.json(await vendorService.getVendorSummary(req.params.vendorId));
    }
    catch (err) {
        next(err);
    }
}
//# sourceMappingURL=vendor.controller.js.map