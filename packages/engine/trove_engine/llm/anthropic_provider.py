"""Anthropic provider (wired in Phase 2).

Activated by ANTHROPIC_API_KEY and a positive TROVE_MAX_COST_USD. Uses the Messages API with
structured outputs (tool use), prompt caching for repeated task context and the Batch API for bulk
wrong-solution generation. The key stays in the orchestrator and never enters a sandbox.
"""

from __future__ import annotations

from typing import Any

from trove_engine.llm.base import CostLedger, LLMError


class AnthropicProvider:
    name = "anthropic"

    def __init__(self, models: dict[str, str], max_cost_usd: float) -> None:
        self.models = models
        self._ledger = CostLedger(max_cost_usd=max_cost_usd)

    def ledger(self) -> CostLedger:
        return self._ledger

    def complete_json(
        self, *, role: str, system: str, prompt: str, schema: dict[str, Any], max_tokens: int
    ) -> Any:
        raise LLMError(
            "the Anthropic provider is wired in Phase 2; set TROVE_LLM=mock to exercise LLM paths now"
        )
