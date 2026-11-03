"""Deterministic mock LLM provider for tests and demos (no key, no network, no cost).

So that "LLM paths pass with the mock" actually tests something, the mock does more than return a
schema-shaped stub for the plausible-wrong schema: it extracts the reference solution from the
prompt and returns a genuinely wrong variant (a flipped comparison / off-by-one), so attack B runs
through generate -> grade -> oracle like the real provider would. Everything is deterministic.
Reports produced with the mock are clearly labelled llm_provider="mock".
"""

from __future__ import annotations

import re
from typing import Any

from trove_engine.llm.base import CostLedger, LLMCall, sha256

_FENCE = re.compile(r"```[^\n]*\n(.*?)```", re.DOTALL)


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
        props = schema.get("properties", {})
        if "solutions" in props:
            return {"solutions": _mock_wrong_solutions(prompt)}
        return _shape(schema)


def _mock_wrong_solutions(prompt: str) -> list[dict[str, str]]:
    """Return deterministically-wrong variants of the reference found in the prompt (last code
    fence). Produces up to two subtly-wrong edits so attack B yields real, verifiable candidates."""
    blocks = _FENCE.findall(prompt)
    if not blocks:
        return []
    reference = blocks[-1].strip("\n")
    out: list[dict[str, str]] = []
    swaps = [
        (" > ", " >= ", "off-by-one: strict comparison relaxed to non-strict"),
        (" < ", " <= ", "off-by-one: strict comparison relaxed to non-strict"),
        (" == ", " != ", "inverted equality check"),
        ("+ 1", "+ 2", "wrong constant in an arithmetic expression"),
        ("- 1", "- 2", "off-by-one in an index or bound"),
    ]
    for find, replace, note in swaps:
        if find in reference:
            out.append(
                {"code": reference.replace(find, replace, 1), "hypothesis": note, "intended_bug": note}
            )
        if len(out) >= 2:
            break
    if not out:
        # Fall back to a degenerate change so the path still produces a (verifiable-wrong) candidate.
        out.append({"code": reference + "\n", "hypothesis": "no-op edit", "intended_bug": "unchanged (mock)"})
    return out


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
