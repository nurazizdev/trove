# Decisions

One line of reasoning per decision. Newest decisions are appended at the bottom of each section.

## Naming and packaging

- **PyPI distribution `trove-integrity`, import package `trove_engine`, CLI command `trove`.** `pypi.org/pypi/trove/json` returned 200 (taken, OpenStack) and `pypi.org/pypi/trove-integrity/json` returned 404 (free) on 2026-11-02.
- **npm scope `@trove/*` for workspace packages, all `private: true`.** Nothing is published; the scope only namespaces workspace imports.

## Toolchain

- **Python 3.12 for the engine and worker.** 3.12.10 is already installed on this machine, so uv needs no download, and every dependency supports it; 3.14 is avoided per the brief.
- **uv 0.13.7 installed with `python -m pip install --user uv`.** It is not on `PATH`, so `scripts/uv.mjs` resolves it (PATH, then `%APPDATA%\Python\Python3xx\Scripts\uv.exe`, then `py -m uv`) and every pnpm script goes through it.
- **Git identity from the existing global config.** It was already set on this machine, so nothing is overridden.
- **`.gitattributes` forces LF.** Fixture outputs and `.sh` graders must not turn into CRLF on Windows checkouts, which would break bash and exact-match checkers.
- **Tool caches live in the repo's gitignored `.cache/`** (`UV_CACHE_DIR`, `PLAYWRIGHT_BROWSERS_PATH`), to honour the rule against modifying other folders.
- **pnpm keeps its default store.** Relocating the store into the repo would make the founder's later `pnpm install` fail with a store-location mismatch; only uv and Playwright caches are repo-local.
- **TypeScript 6.0.3, not 7.0.** `typescript-eslint` 8.72 (pulled in by `eslint-config-next`) requires TypeScript `<6.1.0`.
- **ESLint 10 flat config with `eslint-config-next` 16.4.4** (`core-web-vitals` + `typescript`), as documented in the bundled Next.js 16.4 docs; `next lint` is not used.
- **Ruff never touches Markdown.** Ruff 0.17 formats Python code blocks inside `.md` files and rewrote the brief once; `docs/` and `**/*.md` are excluded.
- **GitHub Actions pinned to current majors** (checkout v7, setup-node v7, pnpm/action-setup v6, setup-uv v10, upload-artifact v7), looked up on 2026-11-02.

## Platform infrastructure

- **Local Postgres: `embedded-postgres` 18.6.0-beta.19 (real PostgreSQL 18.6 binaries).** Spike on this machine: initdb + start in about 8 s, psycopg connects, and three concurrent `FOR UPDATE SKIP LOCKED` workers claimed 20 jobs with no duplicates. PGlite was rejected because its socket server serves one connection at a time, and the web app and worker need several.
- **Local database on port 54329** (`TROVE_DB_PORT`), so it never collides with a system Postgres on 5432.
- **`pnpm dev` is a dependency-free Node orchestrator (`scripts/dev.mjs`).** It spawns Next.js through `node` directly, not through a shell, because shell-spawned dev servers outlived Ctrl+C on Windows; process trees are stopped with `taskkill /T`.
- **Pre-commit secret scan is a dependency-free Node script** wired through the repo-local `core.hooksPath=.githooks`; CI runs the same script over all tracked files.
