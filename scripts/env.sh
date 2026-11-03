# Source from Git Bash (`. scripts/env.sh`) to keep tool caches inside the repo's
# gitignored .cache/ folder and put the user-site uv on PATH for this shell.
TROVE_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export TROVE_ROOT
export UV_CACHE_DIR="$TROVE_ROOT/.cache/uv"
export PLAYWRIGHT_BROWSERS_PATH="$TROVE_ROOT/.cache/ms-playwright"
export npm_config_cache="$TROVE_ROOT/.cache/npm"
export UV_PYTHON_PREFERENCE="only-system"
APPDATA_POSIX="$(cygpath -u "${APPDATA:-}" 2>/dev/null || printf "%s" "${APPDATA:-}")"
for d in "$APPDATA_POSIX/Python/Python314/Scripts" "$APPDATA_POSIX/Python/Python313/Scripts" "$APPDATA_POSIX/Python/Python312/Scripts"; do
  if [ -x "$d/uv.exe" ] || [ -x "$d/uv" ]; then PATH="$d:$PATH"; break; fi
done
export PATH
# Keep the CLI's config/keys inside the repo's gitignored .data/ during development, so running the
# engine never writes to ~/.trove (outside the repo).
export TROVE_HOME="$TROVE_ROOT/.data/trove-home"
