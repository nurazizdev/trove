#!/usr/bin/env node
// Run uv with the given arguments, wherever it is installed (see resolveUv in lib.mjs).
// Example: node scripts/uv.mjs run trove doctor
import { resolveUv, root, run } from "./lib.mjs";

const uv = resolveUv();
const code = await run(uv.command, [...uv.args, ...process.argv.slice(2)], { cwd: root });
process.exit(code);
