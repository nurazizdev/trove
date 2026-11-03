import path from "node:path";

/** Local data directory (gitignored). Overridable with TROVE_DATA_DIR. */
export function dataDir(): string {
  const configured = process.env.TROVE_DATA_DIR?.trim() || ".data";
  return path.isAbsolute(configured) ? configured : path.join(process.cwd(), "..", "..", configured);
}
