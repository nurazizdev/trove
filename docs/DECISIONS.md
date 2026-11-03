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
