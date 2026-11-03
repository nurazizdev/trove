#!/usr/bin/env node
// `pnpm dev`: start the local database, apply migrations, then run the web app and a worker.
//
// - Loads the repository's .env (optional).
// - With DATABASE_URL empty, starts the embedded Postgres in .data/postgres.
// - Ctrl+C stops everything, including child process trees on Windows.
import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import path from "node:path";
import { isWindows, killTree, loadRootEnv, localDatabaseUrl, resolveUv, root } from "./lib.mjs";

loadRootEnv();
const useLocalDb = !process.env.DATABASE_URL;
if (useLocalDb) process.env.DATABASE_URL = localDatabaseUrl();
process.env.TROVE_DATA_DIR ||= ".data";
process.env.TROVE_HOME ||= path.join(root, ".data", "trove-home");
process.env.NEXT_PUBLIC_SITE_URL ||= "http://localhost:3000";

const children = new Map();
let shuttingDown = false;

const colors = { db: 36, migrate: 35, web: 34, worker: 33 };
function prefixed(name, stream, target) {
  let buffer = "";
  stream.setEncoding("utf8");
  stream.on("data", (chunk) => {
    buffer += chunk;
    const lines = buffer.split(/\r?\n/);
    buffer = lines.pop() ?? "";
    for (const line of lines) target.write(`\x1b[${colors[name] ?? 37}m[${name}]\x1b[0m ${line}\n`);
  });
}

// Only .cmd/.bat shims need a shell on Windows; everything spawned here is an executable.
const needsShell = (command) => isWindows && /\.(cmd|bat)$/i.test(command);

function start(name, command, args, { waitFor, env, cwd } = {}) {
  return new Promise((resolve, reject) => {
    const child = spawn(command, args, {
      cwd: cwd ?? root,
      env: { ...process.env, ...env },
      stdio: ["ignore", "pipe", "pipe"],
      shell: needsShell(command),
      detached: !isWindows,
    });
    children.set(name, child);
    prefixed(name, child.stdout, process.stdout);
    prefixed(name, child.stderr, process.stderr);
    let ready = !waitFor;
    if (ready) resolve(child);
    const onData = (chunk) => {
      if (!ready && waitFor.test(String(chunk))) {
        ready = true;
        resolve(child);
      }
    };
    child.stdout.on("data", onData);
    child.on("exit", (code) => {
      children.delete(name);
      if (!ready) reject(new Error(`${name} exited with code ${code} before it was ready`));
      else if (!shuttingDown) {
        console.error(`[dev] ${name} exited with code ${code}; stopping.`);
        shutdown(code ?? 1);
      }
    });
    child.on("error", reject);
  });
}

function runToCompletion(name, command, args) {
  return new Promise((resolve) => {
    const child = spawn(command, args, {
      cwd: root,
      env: process.env,
      stdio: ["ignore", "pipe", "pipe"],
      shell: needsShell(command),
    });
    prefixed(name, child.stdout, process.stdout);
    prefixed(name, child.stderr, process.stderr);
    child.on("exit", (code) => resolve(code ?? 1));
    child.on("error", () => resolve(1));
  });
}

function shutdown(code = 0) {
  if (shuttingDown) return;
  shuttingDown = true;
  const order = ["worker", "web", "db"];
  for (const name of order) {
    const child = children.get(name);
    if (!child) continue;
    if (name === "db" && !isWindows) child.kill("SIGINT");
    else killTree(child);
  }
  setTimeout(() => process.exit(code), 1500);
}

process.on("SIGINT", () => shutdown(0));
process.on("SIGTERM", () => shutdown(0));

try {
  if (useLocalDb) {
    await start("db", process.execPath, [path.join(root, "scripts", "db.mjs")], { waitFor: /ready:/ });
  }
  const migrateScript = path.join(root, "apps", "web", "scripts", "migrate.mjs");
  if (existsSync(migrateScript)) {
    const code = await runToCompletion("migrate", process.execPath, [migrateScript]);
    if (code !== 0) throw new Error("database migrations failed");
  }
  const webDir = path.join(root, "apps", "web");
  const nextBin = path.join(webDir, "node_modules", "next", "dist", "bin", "next");
  await start("web", process.execPath, [nextBin, "dev", "--port", process.env.PORT || "3000"], { cwd: webDir });
  const uv = resolveUv();
  await start("worker", uv.command, [...uv.args, "run", "--package", "trove-worker", "trove-worker"]);
  console.log(`[dev] web: ${process.env.NEXT_PUBLIC_SITE_URL}  database: ${useLocalDb ? "embedded" : "external"}`);
} catch (error) {
  console.error(`[dev] ${error instanceof Error ? error.message : String(error)}`);
  shutdown(1);
}
