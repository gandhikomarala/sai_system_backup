import * as crypto from 'crypto';
import * as fs from 'fs';
import * as path from 'path';

export class Hasher {
  private baseDir: string;

  constructor(baseDir: string) {
    this.baseDir = baseDir;
  }

  /**
   * TODO: Fix shallow hashing.
   * Currently, this only hashes the file's direct content.
   * It SHOULD recursively resolve relative import dependencies (e.g. import ... from './Header')
   * and include their contents in the calculated hash key.
   */
  public computeModuleHash(filePath: string, env: Record<string, string> = {}): string {
    const absolutePath = path.isAbsolute(filePath) ? filePath : path.join(this.baseDir, filePath);
    if (!fs.existsSync(absolutePath)) {
      return '';
    }

    const content = fs.readFileSync(absolutePath, 'utf-8');
    const hash = crypto.createHash('sha256');
    hash.update(content);
    return hash.digest('hex');
  }

  /**
   * Helper to parse import paths from file content.
   */
  public extractImportPaths(content: string): string[] {
    const imports: string[] = [];
    const regex = /import\s+.*?\s+from\s+['"](\..*?)['"]/g;
    let match;
    while ((match = regex.exec(content)) !== null) {
      imports.push(match[1]);
    }
    return imports;
  }
}
