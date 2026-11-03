#!/usr/bin/env node
// Secret scanner for commits and CI (no dependencies).
//
//   node scripts/secret-scan.mjs --staged   scan files staged for commit (pre-commit hook)
//   node scripts/secret-scan.mjs --all      scan every tracked file (CI)
//
// A line can opt out with the marker `secret-scan: allow` (use sparingly, for documented test
// values only). Exits 1 when anything that looks like a real secret is found.
import { execFileSync } from "node:child_process";
import { root } from "./lib.mjs";

const PATTERNS = [
  ["Anthropic API key", /sk-ant-[A-Za-z0-9_-]{20,}/],
  ["OpenAI-style API key", /\bsk-(?:proj-)?[A-Za-z0-9]{32,}\b/],
  ["AWS access key id", /\b(?:AKIA|ASIA)[0-9A-Z]{16}\b/],
  ["GitHub token", /\bgh[pousr]_[A-Za-z0-9]{36,}\b/],
  ["GitHub fine-grained token", /\bgithub_pat_[A-Za-z0-9_]{60,}\b/],
  ["Slack token", /\bxox[abprs]-[A-Za-z0-9-]{10,}\b/],
  ["Resend API key", /\bre_[A-Za-z0-9]{8,}_[A-Za-z0-9]{16,}\b/],
  ["E2B API key", /\be2b_[A-Za-z0-9]{30,}\b/],
  ["Trove API key", /\btrove_(?:live|test)_[A-Za-z0-9]{24,}\b/],
  ["Private key block", /-----BEGIN (?:RSA |EC |DSA |OPENSSH |ENCRYPTED )?PRIVATE KEY-----/],
  ["Stripe secret key", /\b(?:sk|rk)_live_[A-Za-z0-9]{20,}\b/],
  [
    "Credential assignment",
    /\b(?:ANTHROPIC_API_KEY|AWS_SECRET_ACCESS_KEY|S3_SECRET_ACCESS_KEY|GITHUB_CLIENT_SECRET|BETTER_AUTH_SECRET|RESEND_API_KEY|E2B_API_KEY|SENTRY_AUTH_TOKEN|TROVE_CERT_SIGNING_KEY)\s*[:=]\s*["']?[A-Za-z0-9/+_=-]{16,}/,
  ],
];

const SKIP = [/(^|\/)node_modules\//, /pnpm-lock\.yaml$/, /uv\.lock$/, /\.(png|jpe?g|gif|ico|webp|woff2?|ttf|otf|pdf|zip|gz|tar)$/i];

function git(args) {
  return execFileSync("git", args, { cwd: root, encoding: "utf8", maxBuffer: 64 * 1024 * 1024 });
}

function filesToScan(mode) {
  const list =
    mode === "staged"
      ? git(["diff", "--cached", "--name-only", "--diff-filter=ACMR"])
      : git(["ls-files"]);
  return list.split(/\r?\n/).filter((f) => f && !SKIP.some((re) => re.test(f)));
}

function contentOf(file, mode) {
  try {
    return mode === "staged" ? git(["show", `:${file}`]) : git(["show", `HEAD:${file}`]);
  } catch {
    return null; // deleted, binary or not yet committed
  }
}

const mode = process.argv.includes("--staged") ? "staged" : "all";
const findings = [];
for (const file of filesToScan(mode)) {
  const text = contentOf(file, mode);
  if (text === null || text.includes("\u0000")) continue;
  text.split(/\r?\n/).forEach((line, index) => {
    if (line.includes("secret-scan: allow")) return;
    for (const [label, pattern] of PATTERNS) {
      if (pattern.test(line)) findings.push(`${file}:${index + 1}  ${label}`);
    }
  });
}

if (findings.length > 0) {
  console.error("Possible secrets found; refusing to continue:\n" + findings.map((f) => `  ${f}`).join("\n"));
  console.error("Move secrets to .env (gitignored). For documented test values add `secret-scan: allow`.");
  process.exit(1);
}
console.log(`secret-scan: ${mode} files clean`);
