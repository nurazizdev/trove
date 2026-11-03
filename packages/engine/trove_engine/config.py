"""Runtime configuration, read from environment variables (and an optional `.env` file).

Every external service is optional: when its variable is absent the feature is off and the
engine says so in reports. Secrets are only ever read here; they are never copied into a
sandbox environment.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_MODELS: dict[str, str] = {
    # Verified against the current Claude model list when the LLM attacks were written.
    "agent": "claude-opus-5-5",  # tamper agent and hard triage
    "bulk": "claude-sonnet-5-5",  # plausible-wrong generation
    "cheap": "claude-haiku-5-5",  # classification
}


def load_dotenv(path: Path | None = None, *, override: bool = False) -> list[str]:
    """Load KEY=VALUE lines from a .env file into os.environ. Returns the keys that were set.

    Supports comments, blank lines, optional `export ` prefixes and single or double quotes.
    Values already present in the environment win unless `override` is true.
    """
    env_path = path or Path(os.environ.get("TROVE_ENV_FILE", ".env"))
    if not env_path.is_file():
        return []
    loaded: list[str] = []
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].lstrip()
        key, sep, value = line.partition("=")
        if not sep:
            continue
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        elif " #" in value:
            value = value.split(" #", 1)[0].rstrip()
        if not key.replace("_", "").isalnum():
            continue
        if override or key not in os.environ:
            os.environ[key] = value
            loaded.append(key)
    return loaded


def _float_env(name: str, default: float) -> float:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        return float(raw)
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    """A snapshot of the configuration. Secrets are exposed only through explicit accessors."""

    anthropic_configured: bool
    max_cost_usd: float
    models: dict[str, str] = field(default_factory=lambda: dict(DEFAULT_MODELS))
    e2b_configured: bool = False
    api_url: str = "http://localhost:3000"
    trove_home: Path = field(default_factory=lambda: Path.home() / ".trove")
    sandbox_override: str | None = None

    @property
    def llm_enabled(self) -> bool:
        """LLM attacks run only with a key AND a positive spend cap (the default cap is $0)."""
        return self.anthropic_configured and self.max_cost_usd > 0

    @staticmethod
    def anthropic_api_key() -> str | None:
        key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
        return key or None

    @staticmethod
    def e2b_api_key() -> str | None:
        key = os.environ.get("E2B_API_KEY", "").strip()
        return key or None


def get_settings() -> Settings:
    models = dict(DEFAULT_MODELS)
    for role in models:
        override = os.environ.get(f"TROVE_MODEL_{role.upper()}", "").strip()
        if override:
            models[role] = override
    home = os.environ.get("TROVE_HOME", "").strip()
    return Settings(
        anthropic_configured=bool(Settings.anthropic_api_key()),
        max_cost_usd=max(0.0, _float_env("TROVE_MAX_COST_USD", 0.0)),
        models=models,
        e2b_configured=bool(Settings.e2b_api_key()),
        api_url=os.environ.get("TROVE_API_URL", "").strip() or "http://localhost:3000",
        trove_home=Path(home) if home else Path.home() / ".trove",
        sandbox_override=os.environ.get("TROVE_SANDBOX", "").strip() or None,
    )
