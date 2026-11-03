#!/usr/bin/env node
// Local, zero-install Postgres for development (embedded-postgres).
//
// Usage:
//   node scripts/db.mjs            start the cluster and keep it running (Ctrl+C stops it)
//   node scripts/db.mjs --once     start, run a health query, stop (used by tests and doctor)
//
// When DATABASE_URL points somewhere other than this local cluster, the script does nothing:
// production and CI use their own Postgres.
import { existsSync, mkdirSync, readFileSync, rmSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import EmbeddedPostgres from "embedded-postgres";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const dataDir = path.join(root, ".data", "postgres");
const port = Number(process.env.TROVE_DB_PORT ?? 54329);
const user = "trove";
const password = "trove";
const database = "trove";
export const localDatabaseUrl = `postgres://${user}:${password}@127.0.0.1:${port}/${database}`;

const once = process.argv.includes("--once");
const quiet = process.argv.includes("--quiet");

function log(message) {
  if (!quiet) console.log(`[db] ${message}`);
}

function isLocalUrl(url) {
  return url === localDatabaseUrl;
}

/** Remove a postmaster.pid left behind by a crashed run, if its process is gone. */
function clearStalePidFile() {
  const pidFile = path.join(dataDir, "postmaster.pid");
  if (!existsSync(pidFile)) return;
  const pid = Number(readFileSync(pidFile, "utf8").split(/\r?\n/)[0]);
  let alive = false;
  if (Number.isInteger(pid) && pid > 0) {
    try {
      process.kill(pid, 0);
      alive = true;
    } catch {
      alive = false;
    }
  }
  if (!alive) {
    rmSync(pidFile, { force: true });
    log("removed stale postmaster.pid");
  }
}

async function main() {
  const external = process.env.DATABASE_URL;
  if (external && !isLocalUrl(external)) {
    log("DATABASE_URL points to an external database; not starting the local cluster.");
    if (!once) await new Promise(() => {});
    return;
  }

  mkdirSync(path.dirname(dataDir), { recursive: true });
  const pg = new EmbeddedPostgres({
    databaseDir: dataDir,
    user,
    password,
    port,
    persistent: true,
    authMethod: "scram-sha-256",
    initdbFlags: ["--encoding=UTF8", "--locale=C"],
    autoRehydrateSymlinks: true,
    onLog: (message) => {
      if (process.env.TROVE_DB_VERBOSE) console.log(`[postgres] ${String(message).trimEnd()}`);
    },
    onError: (message) => {
      const text = String(message instanceof Error ? message.message : message).trimEnd();
      if (process.env.TROVE_DB_VERBOSE || /FATAL|PANIC/.test(text)) console.error(`[postgres] ${text}`);
    },
  });

  if (!existsSync(path.join(dataDir, "PG_VERSION"))) {
    log(`initialising a new cluster in ${path.relative(root, dataDir)}`);
    await pg.initialise();
  }
  clearStalePidFile();
  await pg.start();

  const client = pg.getPgClient();
  await client.connect();
  const exists = await client.query("SELECT 1 FROM pg_database WHERE datname = $1", [database]);
  if (exists.rowCount === 0) {
    await client.query(`CREATE DATABASE ${database}`);
    log(`created database "${database}"`);
  }
  await client.end();
  log(`ready: ${localDatabaseUrl}`);

  // Keep the event loop alive until a signal arrives; clearing it lets Node exit on its own,
  // which gives embedded-postgres' exit hooks time to run.
  const keepAlive = once ? undefined : setInterval(() => {}, 1 << 30);
  let stopping = false;
  const stop = async () => {
    if (stopping) return;
    stopping = true;
    log("stopping");
    try {
      await pg.stop();
    } finally {
      if (keepAlive) clearInterval(keepAlive);
    }
  };

  if (once) {
    await stop();
    return;
  }
  process.on("SIGINT", stop);
  process.on("SIGTERM", stop);
  process.on("SIGBREAK", stop);
}

main().catch((error) => {
  console.error(`[db] failed: ${error instanceof Error ? error.stack ?? error.message : String(error)}`);
  process.exit(1);
});
