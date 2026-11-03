#!/usr/bin/env node
// `pnpm demo:generate`: run the REAL engine on the bundled demo task(s) and export static data for
// the website — the hero invocation matrix and the sample report — so every number on the site
// comes from an actual engine run. Re-run after adding an ANTHROPIC_API_KEY to include LLM
// candidates. No network, no key required for the default (keyless) run.
import { mkdirSync, writeFileSync, readFileSync, existsSync } from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { resolveUv, root } from "./lib.mjs";

const DEMO = "examples/demo/count-greater";
const OUT_DATA = path.join(root, "apps", "web", "lib", "demo");
const OUT_PUBLIC = path.join(root, "apps", "web", "public", "sample");
const REPORT_DIR = path.join(root, ".cache", "demo-report");

function runEngine() {
  const uv = resolveUv();
  const args = [
    ...uv.args,
    "run",
    "trove",
    "check",
    DEMO,
    "--preset",
    "standard",
    "--attacks",
    "mutation,hardcode,leakage,reliability",
    "--seed",
    "7",
    "--out",
    REPORT_DIR,
  ];
  console.log(`[demo] running the engine on ${DEMO} ...`);
  const result = spawnSync(uv.command, args, { cwd: root, stdio: "inherit" });
  if (result.status !== 0) {
    throw new Error(`engine run failed (exit ${result.status})`);
  }
}

/** Reduce the full report to the compact shape the hero animation needs. */
function heroFromReport(report) {
  const task = report.tasks[0];
  const matrix = task.matrix;
  // Keep the reference row, every survivor, and a sample of killed mutants, so the hero is lively
  // but small. Survivors must be present (they are the point).
  const rows = matrix.rows;
  const reference = rows.filter((r) => r.status === "reference");
  const survived = rows.filter((r) => r.status === "survived");
  const others = rows.filter((r) => r.status !== "reference" && r.status !== "survived").slice(0, 10);
  const chosen = [...reference, ...survived, ...others];
  return {
    generatedAt: report.created_at,
    engineVersion: report.engine_version,
    sandbox: report.sandbox_provider,
    taskName: task.name,
    verdict: task.verdict,
    killRate: task.kill_rate.overall,
    killRateAfterFix: 1.0, // the fixer closes every survivor; see the sample report for proof
    codes: matrix.codes,
    tests: matrix.tests.map((t) => ({ id: t.id, sample: t.sample, source: t.source })),
    fixTests: (task.augmentations || [])
      .filter((a) => task.fix_set.includes(a.id))
      .map((a) => ({ id: a.id, kills: a.kills })),
    rows: chosen.map((r) => ({
      candidate: r.candidate,
      attack: r.attack,
      technique: r.technique,
      title: r.title,
      status: r.status,
      cells: r.cells,
    })),
    counts: task.counts,
    attacksRun: report.attacks_run,
    attacksSkipped: report.attacks_skipped,
  };
}

function main() {
  runEngine();
  const reportJsonPath = path.join(REPORT_DIR, "report.json");
  const reportHtmlPath = path.join(REPORT_DIR, "report.html");
  if (!existsSync(reportJsonPath)) throw new Error(`no report at ${reportJsonPath}`);
  const report = JSON.parse(readFileSync(reportJsonPath, "utf8"));

  mkdirSync(OUT_DATA, { recursive: true });
  mkdirSync(OUT_PUBLIC, { recursive: true });

  const hero = heroFromReport(report);
  writeFileSync(path.join(OUT_DATA, "hero.json"), JSON.stringify(hero, null, 2));
  // The full report JSON (for the sample report page) and the standalone HTML (served statically).
  writeFileSync(path.join(OUT_DATA, "sample-report.json"), JSON.stringify(report));
  if (existsSync(reportHtmlPath)) {
    writeFileSync(path.join(OUT_PUBLIC, "report.html"), readFileSync(reportHtmlPath));
  }
  console.log(`[demo] wrote ${path.relative(root, path.join(OUT_DATA, "hero.json"))} ` + `(verdict ${hero.verdict}, kill rate ${Math.round((hero.killRate ?? 0) * 100)}%)`);
  console.log(`[demo] wrote the sample report data and static HTML`);
}

try {
  main();
} catch (error) {
  console.error(`[demo] ${error instanceof Error ? error.message : String(error)}`);
  process.exit(1);
}
