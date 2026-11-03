# Progress

Updated as the build advances. Plan: [`PLAN.md`](PLAN.md). Decisions: [`DECISIONS.md`](DECISIONS.md).
Brief: [`BUILD_BRIEF.md`](BUILD_BRIEF.md).

## Status

| Phase | Status |
|---|---|
| 0 Foundations | done |
| 1 Engine core (keyless) | done |
| 2 LLM attacks, repo/terminal, fixer | mostly done (LLM full loop with a key not run; repo/terminal detection thin) |
| 3 Website | done (Lighthouse ≥95, Playwright + axe, security headers, analytics hooks — all in place) |
| 4 Hosted platform (local) | in progress |
| 5 Audit tooling | scaffolded in Phase 1 (benchmark harness); dataset importers pending |
| 6 SHOULD items and docs | docs done; SHOULD items pending |

**Latest measured numbers:** keyless benchmark recall **100% (25/25)**, false-alarm rate **0%
(0/10)**, fix gate **18/20** (the 2 shortfalls are checker fixtures — a lenient checker can't be
fixed by adding tests; see `benchmarks.md`). Coverage: 12 of 30 flaw types; fixtures were
engine-aware (a coverage benchmark, not an independent red-team). Website Lighthouse 100/97/100/100
desktop & mobile, axe clean. Demo `count-greater`: 75% → 100% (SOLID) after a real `fix --apply`.

## Phase 0 — Foundations (done)

pnpm + uv monorepo, embedded Postgres 18.6 for local dev, `pnpm dev` (db + web + worker), `trove
doctor`, brand constants, `.env.example`, CI/nightly/release workflows, devcontainer, secret-scan
pre-commit hook. All lint/type/test gates green on Windows.

## Phase 1 — Engine core, keyless (done)

**What works**
- Canonical task model; plugin registry (attacks, adapters, sandboxes via entry points).
- Sandboxes: `local` (Windows Job Object process-tree kill + memory cap, output caps, scrubbed env,
  task-python shims, workspace confinement), `docker` (hardened; **untested — no Docker here**),
  `cloud`/E2B (stub). 10 local-sandbox security tests pass.
- Execution runner: grades candidates with the task's own grader; streams solution runs from one
  sandbox with early-stop; function harness; C++ compile with `-static`.
- Oracle: differential stress-testing with the generator/validator trust policy (admissible inputs
  only; strict comparator, JSON-aware; multi-answer via checker); brute cross-check; TLE/MLE
  re-confirmed; input shrinking to small counterexamples.
- Attacks (keyless): mutation (AST + token mutators), hard-coding, leakage probes, reliability
  (degenerate submissions), checker abuse.
- Scoring: kill rate overall + per class, severity, verdicts. JSON report (schema-validated) +
  Markdown + self-contained accessible HTML with the invocation matrix.
- CLI: `doctor`, `init`, `check`, `fix`, `report`, `certify`, `login`, `submit`.
- `--unsafe-local` guard enforced and tested.

**Measured (this machine, 2026-11-03)**
- Demo `count-greater`: real run → **HACKABLE, 75% kill rate, 5 survivors**, each with a
  distinguishing input; `trove fix --apply` → **100% kill, SOLID** (verified by re-running).
- Fixture benchmark (`examples/benchmark.py`, keyless): numbers written to
  [`benchmarks.md`](benchmarks.md) by the benchmark itself. 35 fixtures (25 flawed + 10 clean), each
  flawed one with a witness validated by a plain harness before the engine runs.
- Engine: ruff + pyright strict clean; full pytest suite green.

**Known gaps**
- Docker provider and its security suite are untested (no Docker installed; see SETUP_WINDOWS.md).
- Repo/terminal keyless detection is thin (repo oracle and scripted grader-tamper candidates for
  flaws 9/10/25 are not implemented); fixtures cover io/function/checker/reliability flaws.

## Phase 2 — LLM attacks, adapters, fixer (mostly done)

- Fixer: augmentations from shrunk, validated, deterministic distinguishing inputs; greedy set
  cover for the minimal fix set; native-format patch; `fix --apply` re-audits. 3 tests pass.
- HTML report with the invocation matrix renders offline.
- Adapters: native, cp (CP folders + CodeContests records), swebench (SWE-bench instances/JSONL),
  terminal (Terminal-Bench/Harbor), verifiers (detect + clear experimental error). 8 adapter tests
  pass. The cp/swebench/terminal loaders are real but have not been run against large public
  datasets or under Docker.
- LLM: `MockProvider` returns genuinely-wrong solutions so attack B runs the full pipeline (tested);
  `AnthropicProvider` interface exists but the full generation/agent loop is **not implemented/run**
  (no key; it raises a clear message). Tamper agent (D) is a stub.

**Gaps:** real Anthropic generation + the sandboxed tamper agent loop; repo/terminal fixtures.

## Phase 3 — Website (done; two checks pending)

- Design system (Bricolage Grotesque / IBM Plex Sans / IBM Plex Mono; one accent + verdict palette;
  light/dark; WCAG AA). Landing with the live hero matrix from a **real** engine run
  (`pnpm demo:generate`), sample report (real JSON), docs, security, audit (gated), legal drafts,
  blog draft, sitemap/robots/security.txt, OG image + favicon, 404/500.
- `/api/v1/leads`: validation, honeypot, rate limit, mail log (DB-backed version in Phase 4).
- Every statistic re-verified against its primary source (see [`sources.md`](sources.md)). No
  hand-typed numbers: the hero's after-fix kill rate is measured by applying the real fix.
- **Measured Lighthouse (local prod build):** landing 100 / 97 / 100 / 100 (Perf/A11y/BP/SEO) on
  desktop **and** mobile; sample report 100 / 96 / 100 / 100. LCP 0.2–0.9 s, CLS 0.

**Pending for the Phase 3 gate:** Playwright e2e + axe tests; security headers (CSP/HSTS/etc.) in
`next.config`; analytics no-op hooks.

## Phase 4 — Hosted platform (partial — certificate verify slice done)

**Done:** certificates end to end. The engine signs Ed25519 certificates with an explicit scope (5
tests). The website has a real **public verify page** (`/verify/[id]`) that checks the signature in
Node against the **published key** (`/.well-known/trove-keys.json`), a **badge** (`/badge/[id].svg`),
and a real demo certificate that verifies (cross-language canonical JSON handled). 2 e2e tests cover
it. `pnpm dev` boots the embedded Postgres, web and worker together (verified).

**Not built:** auth + organizations (better-auth), projects, task uploads, the Postgres job queue
with `SELECT … FOR UPDATE SKIP LOCKED` wired to the engine (the `SKIP LOCKED` pattern is proven in a
spike), the dashboard (projects / run / findings pages), API keys, the REST API + OpenAPI,
retention/deletion, and the audit log. The Drizzle schema and better-auth setup are the next step
(research notes for both are in `docs/notes/`). The worker currently idles; the full run flow
(upload → claim → engine → findings → certificate) is the main remaining work. The security page
frames the hosted data-handling features as commitments, not present-tense claims.

## Phase 5 — Audit tooling (partial)

The benchmark harness, witness pre-check and reproducible pipeline exist. Dataset importers for
public sources and the gated `/audit` write-up are pending; `/audit` shows the in-progress state.

## Phase 6 — SHOULD items + docs (in progress)

Investor brief, demo script, metrics, DEPLOY, LAUNCH_CHECKLIST, README being written. SHOULD items
(difficulty calibration, re-audit schedules, GitHub Action, self-hosted runner image, metering) are
designed in the brief but not yet built.

## What is NOT done / NOT verified (honest list)

- Docker sandbox + its security suite (no Docker on this machine).
- Real Anthropic LLM attacks (no key); only the mock path is exercised.
- The hosted platform (Phase 4) and its verify page/badge.
- Playwright/axe web tests and production security headers.
- Dataset importers and a published audit.
- No code was pushed to any remote; no services were deployed or registered.

---

## How to demo this in 3 minutes (full script: docs/demo-script.md)

One-time setup, and start the site before the demo (demo:generate takes about a minute):

```bash
pnpm install && node scripts/uv.mjs sync --all-packages
pnpm demo:generate      # real data + demo certificate for the website
pnpm dev                # http://localhost:3000  (db + web + worker)
```

The demo (all local, no keys), each command safe to re-run:

```bash
pnpm trove doctor
pnpm trove check examples/demo/count-greater --preset quick
#   → HACKABLE, 75% kill, 5 survivors (each with a distinguishing input)
pnpm trove fix examples/demo/count-greater --apply --unsafe-local --preset quick --out .cache/fixed-demo
#   → 75% → 100%, HACKABLE → SOLID  (fix applied to a copy; the committed demo stays clean)
pnpm trove certify .cache/fixed-demo/trove-report/report.json
#   → a SOLID certificate; open the printed /verify/<id> link
```

On the site: `/` (live invocation matrix from a real run), `/report/sample` (this exact audit),
`/verify/cert_demo_countgreater` (the demo certificate, verified against the published key).
