#!/usr/bin/env node
// Run uv with the given arguments, wherever it is installed (see resolveUv in lib.mjs).
// Example: node scripts/uv.mjs run trove doctor
import path from "node:path";
import { resolveUv, root, run } from "./lib.mjs";

// Keep the CLI's config/keys inside the repo's .data/ during development (so `pnpm trove certify`
// from any shell signs with the same key the site publishes, and never writes to ~/.trove). Real
// users who install the CLI standalone still default to ~/.trove.
if (!process.env.TROVE_HOME) process.env.TROVE_HOME = path.join(root, ".data", "trove-home");

const uv = resolveUv();
const code = await run(uv.command, [...uv.args, ...process.argv.slice(2)], { cwd: root });
process.exit(code);
