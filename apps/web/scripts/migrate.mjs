#!/usr/bin/env node
// Database migrations. The hosted platform's Drizzle schema + migrations land in Phase 4; until then
// this is a no-op that pnpm dev can call safely. When the schema exists, this runs the migrations
// against DATABASE_URL (see docs/DEPLOY.md).
import { existsSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const migrationsDir = path.join(here, "..", "drizzle");

if (!existsSync(migrationsDir)) {
  console.log("[migrate] no migrations yet (hosted platform schema arrives in Phase 4); skipping.");
  process.exit(0);
}
console.log("[migrate] migrations directory present; run drizzle-kit migrate (wired in Phase 4).");
