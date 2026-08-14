import fs from "node:fs";
export function readJson(path) { return JSON.parse(fs.readFileSync(path, "utf8")); }
