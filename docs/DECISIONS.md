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

## Engine oracle and attacks

- **Admissible-input policy for proofs.** A distinguishing input proves a candidate wrong only if it came from the task's generator or passed its validator; official test inputs are admissible by construction. Type-driven function inputs are admissible **only when a validator exists** — without one they are generated but never make a candidate "verified wrong", because a type-mutated call can wander out of spec where the reference and a mutant may legitimately disagree. Function fixtures therefore ship a `validate/` that reads the canonical `{"args","kwargs"}` JSON on stdin.
- **Wrongness comparator.** Trove's own strict comparator decides wrongness by default (so a loose task checker cannot hide a different answer); for `compare: json` tasks it compares structurally with the task's float tolerance, so `2` vs `2.0` or a rounding difference is not a false distinguishing input. When a task declares `multi_answer` and ships a checker, the checker decides instead (checker weaknesses are attack G's job).
- **TLE/MLE proofs are re-confirmed.** A candidate timeout or memory fault counts as distinguishing only if a second run faults again and, for a timeout, the reference finishes under half the limit — so scheduling or process-spawn jitter on Windows never becomes a High finding.
- **Stress-test input sizes are mostly tiny** (1–10), a few medium, and one or two at the maximum, so counterexamples stay small and readable and runs stay fast.
- **Budgets** (mutants / llm / tamper runs / tamper steps / attacker models / oracle inputs): quick 30/5/0/0/1/60, standard 100/10/1/30/1/200, deep 300/30/3/60/3/800. `oracle_inputs` is the shared admissible-input set per task (reference outputs computed once, reused across candidates).
- **Reproducible seeds.** Per-attack RNGs use `seed ^ zlib.crc32(name)`, never the per-process-salted builtin `hash()`.
- **Mutation uses source-span replacement**, not whole-file `ast.unparse`, so diffs show one token and comments survive; opportunities are sampled round-robin by technique so constant mutants cannot crowd out a boundary mutant within budget.
- **Fixtures ship a `witness/`** (a known-wrong solution + the input that exposes it). The benchmark checks each flawed fixture's witness with a plain harness before running the engine: the witness must get AC from the grader and differ from the reference on the stated input. A fixture whose witness fails is broken (fix the fixture); a witness that passes but the engine misses is a genuine recall miss. Manifests and witnesses are committed before the first benchmark run.

## Website

- **`pnpm demo:generate`** runs the real engine on `examples/demo/count-greater` (keyless, standard preset, seed 7) and writes `apps/web/lib/demo/hero.json` (compact invocation matrix for the hero), `apps/web/lib/demo/sample-report.json` (full report for /report/sample) and `apps/web/public/sample/report.html`. Every number on the site therefore comes from a real run; re-running with a key adds LLM candidates.
- **Fonts (self-hosted via `next/font/google`), chosen deliberately, avoiding Inter/Space Grotesk/Geist:** display = Bricolage Grotesque (characterful grotesk), text = IBM Plex Sans (highly readable, technical), mono = IBM Plex Mono (verdicts, code, data — the online-judge voice). Exposed as CSS variables.
- **Colour:** a cool graphite/paper neutral base, ONE brand accent (indigo `--accent`), and a separate semantic verdict palette (AC/WA/TLE/RE/TAMPER/LEAK) used only for data and always paired with a text label. Full light/dark, WCAG AA.
