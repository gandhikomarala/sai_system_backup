import path from "path";
import fs from "fs";

export const MOCK_UPLOAD_DIR = path.join(__dirname, "..", "..", "uploads");

/**
 * Get the local filesystem path for a mock S3 object key.
 */
export function getMockFilePath(key: string): string {
  // Normalize key to avoid path traversal vulnerabilities
  const safeKey = key.replace(/\.\./g, "");
  return path.join(MOCK_UPLOAD_DIR, safeKey);
}

/**
 * Check if the mock file exists locally.
 */
export function checkMockFileExists(key: string): boolean {
  return fs.existsSync(getMockFilePath(key));
}

