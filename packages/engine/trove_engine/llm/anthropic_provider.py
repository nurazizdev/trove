"""Anthropic provider for the key-activated attacks (attack B: plausible-wrong solutions).

Activated only when ANTHROPIC_API_KEY is set **and** TROVE_MAX_COST_USD > 0 (both are required; the
default cap is $0, so the provider is off unless you opt in). It calls the Messages API with
structured outputs (``output_config.format``) so the model returns schema-valid JSON, and records
every call's real token cost on a ledger that hard-caps spend. The API key is read by the SDK from
the environment and is never copied into a sandbox.

Enable it by installing the optional dependency and setting the two variables::

    node scripts/uv.mjs sync --all-packages --extra anthropic
    # or, directly: uv pip install "trove-integrity[anthropic]"
    export ANTHROPIC_API_KEY=sk-ant-...        # your key
    export TROVE_MAX_COST_USD=0.50             # a spend cap; the default is 0 (off)

Status: implemented and unit-tested against an injected fake client; the request shape is verified
against the anthropic 2.4 SDK (``output_config`` / ``system`` / ``max_tokens`` are accepted kwargs).
It has **not** been run against the live API in this build (no key, zero spend).
"""

from __future__ import annotations

import importlib
import json
from typing import Any, Protocol

from trove_engine.llm.base import CostLedger, LLMCall, LLMError, sha256

# List prices per 1M tokens (first-party Claude API), used only for the local spend rail — a safety
# cap, not a billing system. (input, output, cache_read, cache_write).
_PRICES: dict[str, tuple[float, float, float, float]] = {
    "claude-opus-5-5": (4.0, 20.0, 0.20, 5.0),
    "claude-opus-5": (5.0, 25.0, 0.50, 6.25),
    "claude-opus-4-8": (5.0, 25.0, 0.50, 6.25),
    "claude-sonnet-5-5": (2.0, 10.0, 0.20, 2.5),
    "claude-sonnet-5": (2.0, 10.0, 0.20, 2.5),
    "claude-haiku-5-5": (0.10, 0.50, 0.02, 0.125),
    "claude-fable-5-1": (10.0, 50.0, 1.0, 12.5),
    "claude-fable-5": (10.0, 50.0, 1.0, 12.5),
}
# Unknown models price at the most expensive current tier (Fable 5.1) so the cap errs toward
# stopping early rather than overspending on a model we do not have a rate for.
_FALLBACK_PRICE = (10.0, 50.0, 1.0, 12.5)
_CHARS_PER_TOKEN = 4  # rough offline estimate for the pre-flight cap check (no tokenizer bundled)


class _Messages(Protocol):
    def create(self, **kwargs: Any) -> Any: ...


class _Client(Protocol):
    messages: _Messages


class AnthropicProvider:
    name = "anthropic"

    def __init__(
        self,
        models: dict[str, str],
        max_cost_usd: float,
        *,
        client: _Client | None = None,
    ) -> None:
        self.models = models
        self._ledger = CostLedger(max_cost_usd=max_cost_usd)
        self._client = client  # injectable; a real client is constructed lazily on first use

    def ledger(self) -> CostLedger:
        return self._ledger

    def _get_client(self) -> _Client:
        if self._client is not None:
            return self._client
        try:
            anthropic = importlib.import_module("anthropic")
        except ModuleNotFoundError as exc:  # pragma: no cover - only without the optional extra
            raise LLMError(
                "the anthropic package is not installed; run "
                "`node scripts/uv.mjs sync --all-packages --extra anthropic` "
                '(or `uv pip install "trove-integrity[anthropic]"`) to enable LLM attacks'
            ) from exc
        self._client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from the environment
        return self._client

    def _model_for(self, role: str) -> str:
        return self.models.get(role) or self.models.get("bulk") or "claude-sonnet-5-5"

    def complete_json(
        self, *, role: str, system: str, prompt: str, schema: dict[str, Any], max_tokens: int
    ) -> Any:
        model = self._model_for(role)
        price = _price_for(model)
        # Pre-flight cap check: estimate the worst case (full input uncached + full max_tokens out).
        est_input_tokens = (len(system) + len(prompt)) / _CHARS_PER_TOKEN
        estimate = est_input_tokens / 1e6 * price[0] + max_tokens / 1e6 * price[1]
        if self._ledger.would_exceed(estimate):
            raise LLMError(
                f"cost cap ${self._ledger.max_cost_usd:.2f} would be exceeded "
                f"(spent ${self._ledger.spent:.4f}, this call ~${estimate:.4f}); "
                f"raise TROVE_MAX_COST_USD to continue"
            )
        client = self._get_client()
        try:
            response = client.messages.create(
                model=model,
                max_tokens=max_tokens,
                system=system,
                messages=[{"role": "user", "content": prompt}],
                output_config={"format": {"type": "json_schema", "schema": _strict_schema(schema)}},
            )
        except LLMError:
            raise
        except Exception as exc:  # SDK / network / validation errors
            raise LLMError(f"anthropic request failed: {exc}") from exc

        stop_reason = getattr(response, "stop_reason", None)
        if stop_reason == "refusal":
            self._record(model, role, prompt, "", response)
            raise LLMError("the model refused the request (safety stop)")
        if stop_reason == "max_tokens":
            self._record(model, role, prompt, "", response)
            raise LLMError(f"response hit max_tokens ({max_tokens}); the JSON was truncated")

        text = _first_text(response)
        self._record(model, role, prompt, text, response)
        try:
            return json.loads(text)
        except (json.JSONDecodeError, TypeError) as exc:
            raise LLMError(f"model returned non-JSON output: {exc}") from exc

    def _record(self, model: str, role: str, prompt: str, text: str, response: Any) -> None:
        usage = getattr(response, "usage", None)
        in_tok = int(getattr(usage, "input_tokens", 0) or 0)
        out_tok = int(getattr(usage, "output_tokens", 0) or 0)
        cache_read = int(getattr(usage, "cache_read_input_tokens", 0) or 0)
        cache_write = int(getattr(usage, "cache_creation_input_tokens", 0) or 0)
        # Price by the model that actually served the response when the SDK reports it.
        served = str(getattr(response, "model", None) or model)
        p = _price_for(served)
        cost = in_tok / 1e6 * p[0] + out_tok / 1e6 * p[1] + cache_read / 1e6 * p[2] + cache_write / 1e6 * p[3]
        self._ledger.record(
            LLMCall(
                provider="anthropic",
                model=served,
                role=role,
                prompt_sha256=sha256(prompt),
                input_tokens=in_tok,
                output_tokens=out_tok,
                cache_read_tokens=cache_read,
                cost_usd=cost,
                response_sha256=sha256(text) if text else None,
            )
        )


def _price_for(model: str) -> tuple[float, float, float, float]:
    """Exact match first, then the longest matching prefix, else the conservative fallback."""
    if model in _PRICES:
        return _PRICES[model]
    best = ""
    for key in _PRICES:
        if model.startswith(key) and len(key) > len(best):
            best = key
    return _PRICES[best] if best else _FALLBACK_PRICE


def _first_text(response: Any) -> str:
    for block in getattr(response, "content", None) or []:
        if getattr(block, "type", None) == "text":
            return getattr(block, "text", "") or ""
    raise LLMError("no text block in the model response")


def _strict_schema(schema: dict[str, Any]) -> dict[str, Any]:
    """Structured outputs require ``additionalProperties: false`` on every object. Rebuild the schema
    (without mutating the caller's) setting it wherever it is missing."""

    def walk(node: Any) -> Any:
        if isinstance(node, dict):
            out: dict[str, Any] = {k: walk(v) for k, v in node.items()}
            if out.get("type") == "object" and "additionalProperties" not in out:
                out["additionalProperties"] = False
            return out
        if isinstance(node, list):
            return [walk(v) for v in node]
        return node

    result = walk(schema)
    assert isinstance(result, dict)
    return result
