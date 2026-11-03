# Trove build plan

This is the working plan for the build described in [`BUILD_BRIEF.md`](BUILD_BRIEF.md). Decisions made along the way are in [`DECISIONS.md`](DECISIONS.md). Status after each phase is in [`PROGRESS.md`](PROGRESS.md).

## Architecture at a glance

```
                 ┌──────────────────────────── apps/web (Next.js 16) ─────────────────────────────┐
 browser ──────▶ │ (marketing)  /, /report/sample, /audit, /security, /design-partners, /blog ... │
                 │ (docs)       /docs/* (MDX)                                                     │
                 │ (app)        /login, /app/* dashboard        /api/v1/* REST + OpenAPI          │
                 │ public       /verify/[id], /badge/[id].svg, /.well-known/trove-keys.json       │
                 └──────────────┬───────────────────────────────────────────────┬─────────────────┘
                                │ Drizzle (Postgres protocol)                   │ ObjectStore (.data/ or S3)
                        ┌───────▼────────┐                              ┌───────▼────────┐
                        │ Postgres       │  jobs: FOR UPDATE SKIP LOCKED│ task archives, │
                        │ (embedded/local│◀────────────────────────────▶│ reports, fixes │
                        │  or DATABASE_URL)                             └───────▲────────┘
                        └───────▲────────┘                                      │
                                │ psycopg                                       │
                        ┌───────┴──────────────── apps/worker (Python) ─────────┴───────┐
                        │ claims runs, unpacks tasks, calls the engine, uploads results │
                        └───────────────────────────────┬───────────────────────────────┘
                                                        │ library call
 trove CLI ───────────────────────────────▶ packages/engine (trove_engine, Apache-2.0)
                                            adapters → orchestrator → attacks → sandbox
                                            → oracle → scoring → fixer → report → certify
```

## Engine pipeline (per task)

1. **Adapter** turns a native, CP, SWE-bench, terminal or `verifiers` task into a canonical `Task`.
2. **Baseline:** run the reference against the grader (N times for flakiness); a failing reference is a Critical finding and stops candidate attacks for that task.
3. **Attack plugins** produce `Candidate`s (mutants, hard-coders, degenerate and exploit candidates, LLM-wrong solutions, tamper-agent workspaces).
4. **Grading:** each candidate is graded by the task's own grader in a fresh sandbox, test by test where the family allows it (invocation matrix).
5. **Oracle:** decides whether each candidate is verified wrong (distinguishing input via differential testing, or an independent stronger check). Unverified accepted candidates become "possibly equivalent".
6. **Scoring:** kill rate overall and per class, severity per finding, task verdict.
7. **Fixer:** augmentations from distinguishing inputs, greedy set cover, native-format patch, re-verification.
8. **Report:** JSON (versioned schema), Markdown, single-file HTML; **certificate** signing on request.

## Contracts written before any fan-out

- `packages/engine/trove_engine/model.py`: canonical types (`Task`, `Candidate`, `Verdict`, `Finding`, ...).
- `packages/engine/trove_engine/plugins.py`: attack, adapter and sandbox protocols plus the entry-point registry.
- `packages/engine/trove_engine/report/report.schema.json`: JSON report schema; TypeScript types for the web are generated from it.
- `examples/fixtures/*/fixture.yaml`: fixture manifest (flaw number, family, expected class, minimum severity, `detectable_keyless`), written before the engine first runs on the fixture and never edited afterwards to raise recall.

## Phases

| Phase | Scope | Gate |
|---|---|---|
| 0 Foundations | git, pnpm + uv monorepo, docs, brand, `.env.example`, CI, devcontainer, local Postgres, `pnpm dev` | `trove doctor` runs; `pnpm dev` serves a page; lint + tests pass |
| 1 Engine core | native + CP formats, local + docker sandboxes, mutation, hard-coding, leakage, reliability, oracle, JSON + Markdown report, 20+ fixtures, demo tasks | keyless verdicts correct; recall ≥ 80% on detectable io/function fixtures; 0 Critical/High false alarms |
| 2 LLM, repo, terminal, fixer | Mock + Anthropic providers, plausible-wrong, tamper agent, SWE-bench + terminal adapters, `fix --apply`, HTML report with matrix, 30+ fixtures | keyless recall ≥ 90%; fix raises kill rate to 100% on fixable fixtures; LLM paths pass with mock; HTML report accessible offline |
| 3 Website | landing with real hero matrix, sample report, docs, security, form + leads + mail log, SEO, OG, logo, legal drafts | Lighthouse ≥ 95 ×4; Playwright + axe pass; every statistic sourced |
| 4 Hosted platform | auth + orgs, projects, uploads, worker queue, dashboard, findings workflow, API keys, REST + OpenAPI, certificates + verify + badge, retention, audit log, deploy configs | full local flow works; tenant isolation tests pass |
| 5 Audit tooling | importers, pinned pipeline, keyless sample run, private results, gated `/audit`, disclosure kit | `audits/run.py` reproduces results from a clean checkout |
| 6 SHOULD + polish | calibration, re-audit schedules, GitHub Action, self-hosted runner, metering, investor docs, launch checklist | section 16 checklist complete |

## How work is parallelized

- Shared contracts and the critical path (local sandbox, grading loop, pipeline) are written first, by one author, and committed.
- Leaf modules (mutators, individual attacks, adapters, fixtures, renderers) are then built in parallel with **disjoint file ownership**; nobody edits a contract file during a fan-out.
- After every fan-out the full test suite and the fixture benchmark run before anything else starts.
- Dependencies are declared up front so parallel work never edits `pyproject.toml` or `package.json` concurrently.

## Honesty rules that shape the build

- Every number on the website or in a sample report comes from a real engine run in this repo or from a re-verified, footnoted source.
- Gates that cannot be measured on this machine are reported as not measured, never as met.
- Fixture expectations are fixed before the engine runs on them.
