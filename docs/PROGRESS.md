# Progress

Updated as the build advances. Plan: [`PLAN.md`](PLAN.md). Decisions: [`DECISIONS.md`](DECISIONS.md).
Brief: [`BUILD_BRIEF.md`](BUILD_BRIEF.md).

## Status

| Phase | Status |
|---|---|
| 0 Foundations | done |
| 1 Engine core (keyless) | done |
| 2 LLM attacks, repo/terminal, fixer | B implemented (fake-client-tested, SDK-verified, not run live); D not implemented; repo/terminal detection thin |
| 3 Website | done (Lighthouse ≥95, 9 Playwright + axe tests pass, security headers, analytics hooks) |
| 4 Hosted platform (local) | run pipeline works (DB, worker queue, run API/page, verify); auth/orgs pending |
| 5 Audit tooling | pipeline + disclosure kit built; external sources recorded `not_run` (need Docker or reviewed samples) |
| 6 SHOULD items and docs | docs done; SHOULD items pending |

**Latest measured numbers:** keyless benchmark recall **100% (25/25)**, false-alarm rate **0%
(0/10)**, fix gate **18/20** (the 2 shortfalls are checker fixtures — a lenient checker can't be
fixed by adding tests; see `benchmarks.md`). Coverage: 12 of 30 flaw types; fixtures were
engine-aware (a coverage benchmark, not an independent red-team). Website Lighthouse 100/97/100/100
desktop & mobile, axe clean. Demo `count-greater`: 75% → 100% (SOLID) after a real `fix`.

**Gate hygiene (2026-11-03):** `ruff check`, `ruff format --check` and `pyright` (strict) are now
green across the repo, and the full `pytest` suite passes (8 Docker tests skip — no Docker). A batch
of pre-existing ruff findings the keyless build had accumulated (line length, `contextlib.suppress`,
compound asserts, a tmpfs `S108`) was fixed this day; CI has never actually run because there is no
remote (by design), so these had gone uncaught.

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

## Phase 2 — LLM attacks, adapters, fixer

- Fixer: augmentations from shrunk, validated, deterministic distinguishing inputs; greedy set
  cover for the minimal fix set; native-format patch; `fix --apply` re-audits. Tests pass.
- HTML report with the invocation matrix renders offline.
- Adapters: native, cp (CP folders + CodeContests records), swebench (SWE-bench instances/JSONL),
  terminal (Terminal-Bench/Harbor), verifiers (detect + clear experimental error). 8 adapter tests
  pass. The cp/swebench/terminal loaders are real but have not been run against large public
  datasets or under Docker.
- **Attack B (plausible-wrong, LLM):** `MockProvider` returns genuinely-wrong solutions so B runs the
  full generate → grade → oracle pipeline without a key (tested). `AnthropicProvider` is now
  **implemented** — Messages API with structured outputs (`output_config.format`), a hard spend cap
  enforced by the cost ledger, real token-cost accounting, fence-stripping, and refusal/`max_tokens`/
  non-JSON error handling. It is **unit-tested against an injected fake client (11 tests)** and its
  request shape is **verified against the anthropic 2.4 SDK signature**, but it has **not been run
  against the live API** in this build (no key, zero spend). Enable it with
  `sync --all-packages --extra anthropic`, `ANTHROPIC_API_KEY`, and `TROVE_MAX_COST_USD > 0`.
- **Attack D (grader-tampering agent):** **NOT implemented.** The sandboxed red-team agent loop is
  not built. D is always reported as *not tested* (via `implemented = False`), so it is never counted
  as coverage in any report or certificate — not even when a key is present.

**Gaps:** the live Anthropic generation path (needs a key to exercise) and the sandboxed tamper-agent
loop (D); repo/terminal fixtures.

## Phase 3 — Website (done)

- Design system (Bricolage Grotesque / IBM Plex Sans / IBM Plex Mono; one accent + verdict palette;
  light/dark; WCAG AA). Landing with the live hero matrix from a **real** engine run
  (`pnpm demo:generate`), sample report (real JSON), docs, security, audit (gated), legal drafts,
  blog draft, sitemap/robots/security.txt, OG image + favicon, 404/500.
- `/api/v1/leads`: validation, honeypot, rate limit, mail log (DB-backed version in Phase 4).
- Every statistic re-verified against its primary source (see [`sources.md`](sources.md)). No
  hand-typed numbers: the hero's after-fix kill rate is measured by applying the real fix, and the
  attack cards mark the grader-tampering agent (D) as *planned*, not a current capability.
- **Measured Lighthouse (local prod build):** landing 100 / 97 / 100 / 100 (Perf/A11y/BP/SEO) on
  desktop **and** mobile; sample report 100 / 96 / 100 / 100. LCP 0.2–0.9 s, CLS 0.
- **Done (was pending):** 9 Playwright e2e tests + axe checks pass (landing, sample report, docs,
  verify page, keys endpoint, and the lead-storage + mail-log path); production security headers
  (CSP/HSTS/etc.) in `next.config`; cookie-less analytics no-op hooks.

## Phase 4 — Hosted platform (run pipeline works; auth pending)

**Done — the run pipeline, end to end, locally (3 slices):**
- *Schema + migrations.* Drizzle 0.45 schema (organization, project, run, finding, certificate) with
  `org_id NOT NULL` on every tenant-owned table; the run table carries the claim fields (status,
  source_kind, seed, preset, engine_version, lease_expires_at, attempts, error). `migrate.mjs`
  applies migrations under an advisory lock; idempotent (verified by running twice). The DB client is
  lazy, so `next build` with no `DATABASE_URL` keeps every marketing/docs page static.
- *Worker.* The worker claims runs with a single `UPDATE … WHERE id = (SELECT … FOR UPDATE SKIP
  LOCKED LIMIT 1)` + lease, runs the engine outside the lock, then writes findings + report + a signed
  Ed25519 certificate in one transaction. `--once` drains and exits. A `source_kind='upload'` run is
  `blocked` (untrusted; the local provider is not a security boundary) unless
  `TROVE_UNSAFE_LOCAL_UPLOADS=1` (loud banner). The lease is captured at claim and the finalize is
  fenced on it (re-select FOR UPDATE; write only if still `running` with the same lease), so a run
  re-claimed after its lease expires mid-run is finalized exactly once — no duplicate findings or
  certificates. db-marked tests cover concurrent claiming and the fence.
- *Web + CLI.* Dev-only (404 in production until auth) `POST /api/v1/runs` + `GET /api/v1/runs/[id]`,
  a `/runs/[id]` page (status, findings, cert link, auto-refresh), and the verify page now resolves
  certs from the database first, then the file store, then the bundled demo. `trove submit <task>`
  posts, follows the run, and prints the `/verify/<id>` link.
- *Certificates.* The engine signs Ed25519 certs with an explicit scope that lists B (requires a key)
  and D (not implemented) under *not tested* (5 tests); public verify page, badge, published key, and
  a real demo cert that verifies. `pnpm dev` boots the embedded Postgres, web and worker together.

**Verified (this machine, 2026-11-03):** `trove submit examples/demo/count-greater` → queued run →
worker (SKIP LOCKED) → HACKABLE, 75% → `/runs/<id>` renders findings → `/verify/<cert>` reads the
DB-stored certificate and shows "Signature valid".

**Not built:** auth + organizations (better-auth; research notes in `docs/notes/better-auth-drizzle.md`),
the dashboard (projects list), API keys, the public REST API + OpenAPI, retention/deletion, the audit
log, and safe extraction + Docker execution of arbitrary uploaded tasks. Auth is the next slice; until
it lands the run API and pages 404 in production, so a deploy never exposes unauthenticated run data.

## Phase 5 — Audit tooling (pipeline + disclosure kit built)

`audits/run.py` is a reproducible, keyless pipeline: a pinned source manifest (CodeContests-style CP,
Prime Intellect Environments Hub, SWE/terminal) plus a first-party sample, run at a fixed seed/preset
through the engine. It downloads nothing and refuses to run untrusted code on the local provider: an
external source runs only on a human-reviewed sample with `--unsafe-local` (or under Docker), else it
is recorded as `not_run` with the reason. `audits/DISCLOSURE.md` is the coordinated-disclosure kit
(maintainer template, 14–30 day window, pre-publish checklist, log table). Results land in
`audits/results/` (git-ignored); the `/audit` page stays gated behind
`NEXT_PUBLIC_SHOW_AUDIT_RESULTS=true`. **Verified:** the first-party sample runs for real; a cp-format
sample runs with `--unsafe-local`; external sources without a sample record `not_run`. No external
dataset has been downloaded, run, or published.

## Phase 6 — SHOULD items + docs (in progress)

Investor brief, demo script, metrics, DEPLOY, LAUNCH_CHECKLIST, README written. SHOULD items
(difficulty calibration, re-audit schedules, GitHub Action, self-hosted runner image, metering) are
designed in the brief but not yet built.

## What is NOT done / NOT verified (honest list)

- Docker sandbox + its security suite (no Docker on this machine).
- The **live** Anthropic path for attack B: implemented, unit-tested against a fake client, and
  verified against the anthropic 2.4 SDK signature, but never called against the real API (no key).
- Attack D (grader-tampering agent): not implemented at all.
- Phase 4 remaining: auth + organizations, the dashboard, the public REST API, and safe extraction +
  Docker execution of arbitrary uploaded tasks (the run pipeline itself — queue, worker, run/verify
  pages — is built and verified; the run API/pages are dev-only until auth).
- Dataset importers have not been run against real public datasets (no Docker / no reviewed samples);
  no audit has been published.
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
