# Progress

Updated at the end of every phase of [`BUILD_BRIEF.md`](BUILD_BRIEF.md). Plan: [`PLAN.md`](PLAN.md). Decisions: [`DECISIONS.md`](DECISIONS.md).

## Status

| Phase | Status |
|---|---|
| 0 Foundations | done |
| 1 Engine core (keyless) | in progress |
| 2 LLM attacks, repo and terminal tasks, fixer | not started |
| 3 Website | not started |
| 4 Hosted platform (local) | not started |
| 5 Audit tooling | not started |
| 6 SHOULD items and polish | not started |

---

## Phase 0: Foundations (done)

**What works**
- One git repository at `E:\Github\trove` (no remote). `.gitattributes` forces LF, and a pre-commit hook (`.githooks/pre-commit`) runs the secret scan on every commit.
- pnpm workspace (`apps/web`, `packages/brand`, `packages/report-ui`) and uv workspace (`packages/engine`, `apps/worker`), pinned to Python 3.12.
- `trove doctor` checks the engine Python, task toolchains (Python, Git Bash, Node, g++ with `-static`), Docker, gVisor, the selected sandbox provider, LLM key and spend cap, E2B, disk and versions.
- `pnpm dev` starts the embedded Postgres 18.6 (`.data/postgres`, port 54329), the Next.js 16.4 web app on http://localhost:3000 and the Python worker. Stopping it leaves no `postgres`, `python` or `next` processes behind (checked).
- Brand constants live in `packages/brand/brand.json`; the engine copy is checked by a test.
- `.env.example` documents every variable; with it empty, everything runs locally.
- CI workflows (`.github/workflows/ci.yml`, `nightly.yml`, `release.yml`) and a devcontainer are ready for when the repo is pushed. They were not run (no remote).

**Commands**
```bash
pnpm install
node scripts/uv.mjs sync --all-packages
pnpm trove doctor
pnpm dev
pnpm lint && pnpm typecheck && pnpm test
```

**Test results (2026-11-02, this machine)**
- Python: `ruff check` clean, `ruff format --check` clean, `pyright` strict: 0 errors, `pytest`: 8 passed.
- Web: `eslint` clean, `next typegen && tsc --noEmit` clean, `vitest`: 2 passed, `next build` succeeded.

**Known gaps**
- Docker is not installed, so the secure sandbox and its security suite cannot run yet (`docs/SETUP_WINDOWS.md`).
- CI files reference scripts that later phases add (`examples/benchmark.py`, `test:e2e`, Dockerfiles).
