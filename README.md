# Trove

**Trove finds the reward hacks in AI training tasks before the model does, then proves the fix.**

Trove is a test-integrity platform for teams that build RL environments and coding tasks. It attacks each task's grader the way a reward-hacking model would, reports exactly which wrong solutions get through, proves each finding with a distinguishing input, writes the minimal tests that close every gap, and issues a signed certificate.

This repository is a monorepo:

| Path | What | License |
|---|---|---|
| `packages/engine` | Python engine and `trove` CLI (`trove-integrity`) | Apache-2.0 |
| `apps/web` | Next.js site, docs, dashboard and REST API | proprietary |
| `apps/worker` | Python worker for the hosted platform | proprietary |
| `packages/report-ui`, `packages/brand` | shared UI and brand constants | proprietary |
| `examples/` | demo tasks and the seeded-flaw fixture benchmark | Apache-2.0 |
| `audits/` | public-audit pipeline (results stay private) | proprietary |
| `docs/` | plan, progress, decisions, setup and launch docs | — |

## Quickstart (no accounts, no API keys)

```bash
pnpm install
node scripts/uv.mjs sync --all-packages
pnpm trove doctor
pnpm dev            # embedded Postgres + web app on http://localhost:3000 + worker
```

On Windows, see [`docs/SETUP_WINDOWS.md`](docs/SETUP_WINDOWS.md). Progress and the full command reference are in [`docs/PROGRESS.md`](docs/PROGRESS.md).
