// Shared helpers for the repository's Node scripts (no dependencies).
import { existsSync, readFileSync } from "node:fs";
import { spawn, spawnSync } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";

export const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
export const isWindows = process.platform === "win32";

/** Parse a .env file (KEY=VALUE, comments, quotes, `export` prefixes). */
export function parseDotenv(text) {
  const out = {};
  for (const raw of text.split(/\r?\n/)) {
    let line = raw.trim();
    if (!line || line.startsWith("#")) continue;
    if (line.startsWith("export ")) line = line.slice(7).trimStart();
    const eq = line.indexOf("=");
    if (eq <= 0) continue;
    const key = line.slice(0, eq).trim();
    let value = line.slice(eq + 1).trim();
    if (value.length >= 2 && (value[0] === '"' || value[0] === "'") && value.at(-1) === value[0]) {
      value = value.slice(1, -1);
    } else if (value.includes(" #")) {
      value = value.slice(0, value.indexOf(" #")).trimEnd();
    }
    if (/^[A-Za-z_][A-Za-z0-9_]*$/.test(key)) out[key] = value;
  }
  return out;
}

/** Load the repository's .env into process.env without overriding variables already set. */
export function loadRootEnv() {
  const file = path.join(root, ".env");
  if (!existsSync(file)) return {};
  const parsed = parseDotenv(readFileSync(file, "utf8"));
  for (const [key, value] of Object.entries(parsed)) {
    if (process.env[key] === undefined) process.env[key] = value;
  }
  return parsed;
}

export function localDatabaseUrl() {
  const port = Number(process.env.TROVE_DB_PORT || 54329);
  return `postgres://trove:trove@127.0.0.1:${port}/trove`;
}

/**
 * Resolve the uv executable: PATH first, then the user-site install created by
 * `python -m pip install --user uv` on Windows, then `py -m uv` / `python -m uv`.
 * Returns { command, args } where args are prefix arguments.
 */
export function resolveUv() {
  const probe = (command, args = []) => {
    const result = spawnSync(command, [...args, "--version"], { encoding: "utf8", shell: false });
    return result.status === 0;
  };
  if (process.env.UV && existsSync(process.env.UV)) return { command: process.env.UV, args: [] };
  if (probe("uv")) return { command: "uv", args: [] };
  if (isWindows && process.env.APPDATA) {
    for (const version of ["Python314", "Python313", "Python312"]) {
      const candidate = path.join(process.env.APPDATA, "Python", version, "Scripts", "uv.exe");
      if (existsSync(candidate)) return { command: candidate, args: [] };
    }
  }
  if (!isWindows) {
    const home = process.env.HOME ?? "";
    for (const candidate of [path.join(home, ".local", "bin", "uv"), path.join(home, ".cargo", "bin", "uv")]) {
      if (existsSync(candidate)) return { command: candidate, args: [] };
    }
  }
  for (const [command, args] of [
    ["py", ["-m", "uv"]],
    ["python", ["-m", "uv"]],
    ["python3", ["-m", "uv"]],
  ]) {
    if (probe(command, args)) return { command, args };
  }
  throw new Error(
    "uv was not found. Install it with `python -m pip install --user uv` (see docs/SETUP_WINDOWS.md).",
  );
}

/** Spawn a command with inherited stdio and resolve with its exit code. */
export function run(command, args, options = {}) {
  return new Promise((resolve) => {
    const child = spawn(command, args, { stdio: "inherit", cwd: root, ...options });
    child.on("exit", (code, signal) => resolve(code ?? (signal ? 1 : 0)));
    child.on("error", (error) => {
      console.error(error.message);
      resolve(1);
    });
  });
}

/** Kill a process and all of its children (Windows needs taskkill /T). */
export function killTree(child) {
  if (!child || child.exitCode !== null || child.pid === undefined) return;
  if (isWindows) {
    spawnSync("taskkill", ["/pid", String(child.pid), "/T", "/F"], { stdio: "ignore" });
  } else {
    try {
      process.kill(-child.pid, "SIGTERM");
    } catch {
      child.kill("SIGTERM");
    }
  }
}
