# Trove

**Trove finds the reward hacks in AI training tasks before the model does, then proves the fix.**

Trove is a test-integrity platform for teams that build RL environments and coding tasks for AI
labs. It attacks each task's grader the way a reward-hacking model would — with mutants,
plausible-but-wrong solutions, hard-coders, leakage probes and grader-reliability checks (a red-team
grader-tampering agent is planned, not yet built) — reports exactly which wrong solutions get
through, proves each finding with a distinguishing input, writes the minimal set of new tests that
closes every gap, and issues a signed integrity certificate.

```bash
pnpm install
node scripts/uv.mjs sync --all-packages
pnpm trove doctor
pnpm trove check examples/demo/count-greater --preset quick   # → HACKABLE, with proof
pnpm trove fix  examples/demo/count-greater --apply --unsafe-local --out .cache/fixed-demo  # → 75% → 100%, SOLID (original untouched)
pnpm dev        # website + local Postgres + worker at http://localhost:3000
```

Runs fully locally with **zero accounts and zero API keys**. The mutation, hard-coding, leakage and
reliability attacks need no model; installing the optional `anthropic` extra
(`node scripts/uv.mjs sync --all-packages --extra anthropic`) and adding an `ANTHROPIC_API_KEY` with
a spend cap (`TROVE_MAX_COST_USD > 0`) lights up the plausible-wrong attack (B) — no code changes.
(The grader-tampering agent is planned; a key does not enable it.)

## Repository

| Path | What | License |
|---|---|---|
| `packages/engine` | Python engine + `trove` CLI (`trove-integrity`) | Apache-2.0 |
| `apps/web` | Next.js 16 site, docs, dashboard and REST API | proprietary |
| `apps/worker` | Python worker for the hosted platform | proprietary |
| `packages/brand`, `packages/report-ui` | shared brand + UI | proprietary |
| `examples/` | demo task, 35-fixture seeded-flaw benchmark | Apache-2.0 |
| `audits/` | public-audit pipeline (results private) | proprietary |
| `docs/` | plan, progress, decisions, setup, deploy, investor brief | — |

## Architecture

```
trove CLI ─▶ packages/engine (adapters → orchestrator → attacks → sandbox → oracle → scoring → fixer → report → certify)
browser   ─▶ apps/web (marketing · docs · dashboard · /api/v1) ─▶ Postgres ─▶ apps/worker ─▶ engine
```

The engine turns any task (native format, or competitive-programming / SWE-bench / Terminal-Bench /
`verifiers` via adapters) into a canonical model, runs attacks that generate candidate solutions,
grades each with the task's own grader in a sandbox, and uses an oracle (competitive-programming
stress testing) to decide which candidates are *verified wrong*. Survivors become findings; the
fixer writes the tests that kill them.

## Status

See [`docs/PROGRESS.md`](docs/PROGRESS.md) for exactly what is built and verified (and what isn't).
Highlights, all measured on a real run:

- Demo `count-greater`: **HACKABLE, 75% kill rate**; `trove fix --apply` → **100%, SOLID**.
- Seeded-flaw benchmark (keyless): **100% recall, 0 false alarms** on the current 35-fixture suite
  (25 flawed covering 12 of the 30 flaw types + 10 clean; a coverage/regression benchmark, not an
  independent red-team — see [`docs/benchmarks.md`](docs/benchmarks.md)).
- Website Lighthouse (local prod build): **100 / 97 / 100 / 100** (Perf/A11y/BP/SEO), axe clean.

## Documentation

- [`docs/SETUP_WINDOWS.md`](docs/SETUP_WINDOWS.md) — Windows setup, Docker + gVisor later.
- [`packages/engine/TASK_FORMAT.md`](packages/engine/TASK_FORMAT.md) — the native task format.
- [`docs/DEPLOY.md`](docs/DEPLOY.md) · [`docs/LAUNCH_CHECKLIST.md`](docs/LAUNCH_CHECKLIST.md) —
  going to production.
- [`docs/demo-script.md`](docs/demo-script.md) — a 3-minute live demo.
- [`docs/DECISIONS.md`](docs/DECISIONS.md) — why things are built the way they are.

## Development

```bash
pnpm lint         # ruff + eslint
pnpm typecheck    # pyright (strict) + tsc
pnpm test         # pytest + vitest
pnpm --filter @trove/web test:e2e   # Playwright + axe
node scripts/uv.mjs run python examples/benchmark.py --quick   # the engine's own benchmark
```

No code is pushed to any remote and nothing is deployed; the founder does that (see the launch
checklist). The engine and CLI are open-source (Apache-2.0); the apps are proprietary.
