import * as fs from 'fs';
import * as path from 'path';
import * as vm from 'vm';
import { Hasher } from './Hasher';

export interface CacheEntry {
  key: string;
  filePath: string;
  script: vm.Script;
  bytecode?: Buffer;
  deps: string[];
  timestamp: number;
}

export interface CacheStats {
  total_cached_modules: number;
  cache_hit_count: number;
  v8_bytecode_hits: number;
  invalidation_count: number;
  mean_warm_boot_ms: number;
}

export class BootCache {
  private cache: Map<string, CacheEntry> = new Map();
  private maxCapacity: number = 50;
  private hasher: Hasher;
  private hitCount: number = 0;
  private bytecodeHitCount: number = 0;
  private invalidationCount: number = 0;
  private warmBootTimes: number[] = [];

  constructor(baseDir: string, capacity: number = 50) {
    this.baseDir = baseDir;
    this.maxCapacity = capacity;
    this.hasher = new Hasher(baseDir);
  }

  private baseDir: string;

  /**
   * TODO: Fix V8 bytecode caching & LRU Eviction.
   * Currently, compiling code does not produce or save vm.Script cachedData (V8 Bytecode).
   * Also, cache growth is unbounded (maxCapacity is ignored).
   */
  public compileAndCache(filePath: string): { result: any; executionTimeMs: number; isWarm: boolean; usedBytecode: boolean } {
    const startTime = Date.now();
    const absolutePath = path.isAbsolute(filePath) ? filePath : path.join(this.baseDir, filePath);
    const key = this.hasher.computeModuleHash(absolutePath);

    if (this.cache.has(key)) {
      this.hitCount++;
      const entry = this.cache.get(key)!;
      // Re-run cached entry
      const context = vm.createContext({ console, exports: {}, module: { exports: {} }, require });
      entry.script.runInContext(context);
      const executionTime = Date.now() - startTime;
      this.warmBootTimes.push(executionTime);
      return { result: context.module.exports, executionTimeMs: executionTime, isWarm: true, usedBytecode: !!entry.bytecode };
    }

    const code = fs.readFileSync(absolutePath, 'utf-8');
    
    // Compile script without creating V8 cachedData bytecode (defect)
    const script = new vm.Script(code, { filename: absolutePath });

    const entry: CacheEntry = {
      key,
      filePath: absolutePath,
      script,
      deps: this.hasher.extractImportPaths(code),
      timestamp: Date.now()
    };

    // Unbounded insertion (defect: no LRU eviction check against this.maxCapacity)
    this.cache.set(key, entry);

    const context = vm.createContext({ console, exports: {}, module: { exports: {} }, require });
    script.runInContext(context);
    const executionTime = Date.now() - startTime;
    return { result: context.module.exports, executionTimeMs: executionTime, isWarm: false, usedBytecode: false };
  }

  /**
   * TODO: Implement transitive graph invalidation.
   * Should invalidate the modified file's cache entry AND any parent modules that import it.
   */
  public invalidateFile(filePath: string): void {
    const absolutePath = path.isAbsolute(filePath) ? filePath : path.join(this.baseDir, filePath);
    for (const [key, entry] of this.cache.entries()) {
      if (entry.filePath === absolutePath) {
        this.cache.delete(key);
        this.invalidationCount++;
      }
    }
  }

  public getStats(): CacheStats {
    const totalWarm = this.warmBootTimes.length;
    const meanMs = totalWarm > 0 ? this.warmBootTimes.reduce((a, b) => a + b, 0) / totalWarm : 0;

    return {
      total_cached_modules: this.cache.size,
      cache_hit_count: this.hitCount,
      v8_bytecode_hits: this.bytecodeHitCount,
      invalidation_count: this.invalidationCount,
      mean_warm_boot_ms: Number(meanMs.toFixed(2))
    };
  }

  public saveReport(outPath: string): void {
    const dir = path.dirname(outPath);
    if (!fs.existsSync(dir)) {
      fs.mkdirSync(dir, { recursive: true });
    }
    fs.writeFileSync(outPath, JSON.stringify(this.getStats(), null, 2));
  }
}
