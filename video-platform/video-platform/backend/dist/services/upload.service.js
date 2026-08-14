"use strict";
var __importDefault = (this && this.__importDefault) || function (mod) {
    return (mod && mod.__esModule) ? mod : { "default": mod };
};
Object.defineProperty(exports, "__esModule", { value: true });
exports.MOCK_UPLOAD_DIR = void 0;
exports.getMockFilePath = getMockFilePath;
exports.checkMockFileExists = checkMockFileExists;
const path_1 = __importDefault(require("path"));
const fs_1 = __importDefault(require("fs"));
exports.MOCK_UPLOAD_DIR = path_1.default.join(__dirname, "..", "..", "uploads");
/**
 * Get the local filesystem path for a mock S3 object key.
 */
function getMockFilePath(key) {
    // Normalize key to avoid path traversal vulnerabilities
    const safeKey = key.replace(/\.\./g, "");
    return path_1.default.join(exports.MOCK_UPLOAD_DIR, safeKey);
}
/**
 * Check if the mock file exists locally.
 */
function checkMockFileExists(key) {
    return fs_1.default.existsSync(getMockFilePath(key));
}
//# sourceMappingURL=upload.service.js.map