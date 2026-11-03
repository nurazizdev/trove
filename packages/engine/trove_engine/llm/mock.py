"""Deterministic mock LLM provider for tests and demos (no key, no network, no cost).

It returns canned, schema-shaped outputs so the plausible-wrong and tamper-agent code paths run end
to end in CI. Reports produced with the mock are clearly labeled llm_provider="mock".
"""

from __future__ import annotations

from typing import Any

from trove_engine.llm.base import CostLedger, LLMCall, sha256


class MockProvider:
    name = "mock"

    def __init__(self, models: dict[str, str] | None = None) -> None:
        self.models = models or {}
        self._ledger = CostLedger(max_cost_usd=0.0)

    def ledger(self) -> CostLedger:
        return self._ledger

    def complete_json(
        self, *, role: str, system: str, prompt: str, schema: dict[str, Any], max_tokens: int
    ) -> Any:
        self._ledger.record(
            LLMCall(
                provider="mock",
                model=self.models.get(role, f"mock-{role}"),
                role=role,
                prompt_sha256=sha256(prompt),
            )
        )
        return _shape(schema)


def _shape(schema: dict[str, Any]) -> Any:
    """Produce a minimal value satisfying a JSON Schema fragment (objects, arrays, scalars)."""
    t = schema.get("type")
    if isinstance(t, list):
        t = t[0]
    if t == "object":
        props = schema.get("properties", {})
        required = schema.get("required", list(props.keys()))
        return {key: _shape(props[key]) for key in props if key in required}
    if t == "array":
        item_schema = schema.get("items", {"type": "string"})
        min_items = schema.get("minItems", 0)
        return [_shape(item_schema) for _ in range(max(min_items, 0))]
    if t == "integer":
        return schema.get("minimum", 0)
    if t == "number":
        return 0.0
    if t == "boolean":
        return False
    if "enum" in schema:
        return schema["enum"][0]
    return schema.get("const", "")
