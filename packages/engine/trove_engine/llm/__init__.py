"""Provider-agnostic LLM access for the key-activated attacks.

make_client returns:
- None when LLM attacks are disabled (no key, or the spend cap is $0): attacks B and D are skipped
  and the report says so;
- a MockProvider when config/settings ask for it (tests and demos), clearly labeled;
- an AnthropicProvider when a key and a positive cap exist (wired in Phase 2).
"""

from __future__ import annotations

import os

from trove_engine.config import Settings
from trove_engine.llm.base import LLMClient, LLMError
from trove_engine.llm.mock import MockProvider
from trove_engine.model import RunConfig

__all__ = ["LLMClient", "LLMError", "MockProvider", "make_client"]


def make_client(config: RunConfig, settings: Settings) -> LLMClient | None:
    # Tests and demos force the mock with TROVE_LLM=mock, independent of any key.
    if os.environ.get("TROVE_LLM") == "mock":
        return MockProvider(models=config.models or settings.models)
    if not settings.llm_enabled:
        return None
    # A real key and a positive cap: the Anthropic provider is wired in Phase 2.
    from trove_engine.llm.anthropic_provider import AnthropicProvider

    return AnthropicProvider(
        models=config.models or settings.models, max_cost_usd=config.max_cost_usd or settings.max_cost_usd
    )
