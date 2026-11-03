#!/usr/bin/env node
// Apply the hosted-platform Drizzle migrations against DATABASE_URL. Safe to run repeatedly
// (migrations are idempotent) and safe when there is nothing to do: with no DATABASE_URL, or before
// any migration has been generated, it prints a line and exits 0 so `pnpm dev` and CI stay green.
import { existsSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const migrationsFolder = path.join(here, "..", "drizzle");

if (!process.env.DATABASE_URL) {
  console.log("[migrate] DATABASE_URL not set; skipping (set it to apply migrations).");
  process.exit(0);
}
if (!existsSync(path.join(migrationsFolder, "meta", "_journal.json"))) {
  console.log("[migrate] no migrations generated yet; skipping.");
  process.exit(0);
}

const { drizzle } = await import("drizzle-orm/node-postgres");
const { migrate } = await import("drizzle-orm/node-postgres/migrator");
const pg = (await import("pg")).default;

const pool = new pg.Pool({ connectionString: process.env.DATABASE_URL, max: 2 });
const lock = await pool.connect();
try {
  // Serialize concurrent migrators (web + worker + CI) on one advisory lock.
  await lock.query("select pg_advisory_lock(727274)");
  await migrate(drizzle({ client: pool }), { migrationsFolder });
  console.log("[migrate] migrations applied.");
} catch (err) {
  console.error("[migrate] failed:", err instanceof Error ? err.message : err);
  process.exitCode = 1;
} finally {
  await lock.query("select pg_advisory_unlock(727274)").catch(() => {});
  lock.release();
  await pool.end();
}
