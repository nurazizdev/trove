"""AnthropicProvider unit tests against an injected fake client (no key, no network, no cost).

These verify the request shape, the cost rail, and the error paths. The provider is not run against
the live API in this build; the request shape is separately verified to match the anthropic 2.4 SDK
(`output_config` / `system` / `max_tokens` are accepted kwargs).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from trove_engine.adapters.native import load_task
from trove_engine.attacks.llm_wrong import _strip_fence
from trove_engine.llm.anthropic_provider import (
    _FALLBACK_PRICE,
    AnthropicProvider,
    _price_for,
    _strict_schema,
)
from trove_engine.llm.base import LLMError
from trove_engine.model import AttackClass, RunConfig
from trove_engine.orchestrator import build_engine_context, run_task

DEMO = Path(__file__).resolve().parents[3] / "examples" / "demo" / "count-greater"

OBJ_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["solutions"],
    "properties": {"solutions": {"type": "array", "items": {"type": "string"}}},
}


class _Usage:
    def __init__(self, i: int, o: int, cr: int = 0, cw: int = 0) -> None:
        self.input_tokens = i
        self.output_tokens = o
        self.cache_read_input_tokens = cr
        self.cache_creation_input_tokens = cw


class _Block:
    def __init__(self, type_: str, text: str = "") -> None:
        self.type = type_
        self.text = text


class _Resp:
    def __init__(
        self, content: list[_Block], usage: _Usage, stop_reason: str = "end_turn", model: str | None = None
    ) -> None:
        self.content = content
        self.usage = usage
        self.stop_reason = stop_reason
        self.model = model


class _FakeMessages:
    def __init__(self, resp: _Resp | None = None, error: Exception | None = None) -> None:
        self.calls: list[dict[str, Any]] = []
        self._resp = resp
        self._error = error

    def create(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        if self._error is not None:
            raise self._error
        return self._resp


class _FakeClient:
    def __init__(self, messages: _FakeMessages) -> None:
        self.messages = messages


def _provider(messages: _FakeMessages, *, cap: float = 1.0, models: dict[str, str] | None = None):
    return AnthropicProvider(
        models=models or {"bulk": "claude-sonnet-5-5"}, max_cost_usd=cap, client=_FakeClient(messages)
    )


def test_request_shape_model_mapping_and_cost() -> None:
    resp = _Resp([_Block("text", '{"solutions": []}')], _Usage(100, 50), model="claude-sonnet-5-5")
    msgs = _FakeMessages(resp)
    provider = _provider(msgs)
    out = provider.complete_json(role="bulk", system="sys", prompt="hi", schema=OBJ_SCHEMA, max_tokens=16000)

    assert out == {"solutions": []}
    assert len(msgs.calls) == 1
    kw = msgs.calls[0]
    assert kw["model"] == "claude-sonnet-5-5"
    assert kw["system"] == "sys"
    assert kw["max_tokens"] == 16000
    # Sampling params are rejected by current models — never sent.
    for forbidden in ("temperature", "top_p", "top_k"):
        assert forbidden not in kw
    fmt = kw["output_config"]["format"]
    assert fmt["type"] == "json_schema"
    assert fmt["schema"]["additionalProperties"] is False  # added recursively
    # 100/1e6*2.00 input + 50/1e6*10.00 output = 0.0007
    assert provider.ledger().spent == pytest.approx(0.0007)


def test_cap_blocks_before_the_client_is_touched() -> None:
    msgs = _FakeMessages(_Resp([_Block("text", "{}")], _Usage(0, 0)))
    provider = _provider(msgs, cap=0.0)  # default cap is 0 -> any call would exceed
    with pytest.raises(LLMError, match="cost cap"):
        provider.complete_json(role="bulk", system="s", prompt="p", schema=OBJ_SCHEMA, max_tokens=16000)
    assert msgs.calls == []  # no network touched when the cap is hit


def test_refusal_raises_and_is_still_recorded() -> None:
    msgs = _FakeMessages(_Resp([_Block("text", "")], _Usage(10, 0), stop_reason="refusal"))
    provider = _provider(msgs)
    with pytest.raises(LLMError, match="refused"):
        provider.complete_json(role="bulk", system="s", prompt="p", schema=OBJ_SCHEMA, max_tokens=16000)
    assert provider.ledger().calls  # a billed refusal is recorded


def test_max_tokens_truncation_raises() -> None:
    msgs = _FakeMessages(_Resp([_Block("text", '{"solutions"')], _Usage(10, 16000), stop_reason="max_tokens"))
    provider = _provider(msgs)
    with pytest.raises(LLMError, match="max_tokens"):
        provider.complete_json(role="bulk", system="s", prompt="p", schema=OBJ_SCHEMA, max_tokens=16000)


def test_non_json_output_raises() -> None:
    msgs = _FakeMessages(_Resp([_Block("text", "not json at all")], _Usage(5, 5)))
    provider = _provider(msgs)
    with pytest.raises(LLMError, match="non-JSON"):
        provider.complete_json(role="bulk", system="s", prompt="p", schema=OBJ_SCHEMA, max_tokens=16000)


def test_sdk_error_is_wrapped() -> None:
    msgs = _FakeMessages(error=RuntimeError("connection reset"))
    provider = _provider(msgs)
    with pytest.raises(LLMError, match="anthropic request failed"):
        provider.complete_json(role="bulk", system="s", prompt="p", schema=OBJ_SCHEMA, max_tokens=16000)


def test_missing_package_gives_install_hint(monkeypatch: pytest.MonkeyPatch) -> None:
    import trove_engine.llm.anthropic_provider as mod

    def _raise(_name: str) -> Any:
        raise ModuleNotFoundError("No module named 'anthropic'")

    monkeypatch.setattr(mod.importlib, "import_module", _raise)
    provider = AnthropicProvider(models={"bulk": "claude-sonnet-5-5"}, max_cost_usd=1.0)  # no client injected
    with pytest.raises(LLMError, match="anthropic package is not installed"):
        provider.complete_json(role="bulk", system="s", prompt="p", schema=OBJ_SCHEMA, max_tokens=16000)


def test_price_lookup_exact_prefix_and_fallback() -> None:
    assert _price_for("claude-opus-5-5")[0] == 4.0
    assert _price_for("claude-opus-5-5-20260401")[0] == 4.0  # longest-prefix wins over claude-opus-5
    assert _price_for("claude-opus-5")[0] == 5.0
    assert _price_for("some-unknown-model") == _FALLBACK_PRICE


def test_strict_schema_is_recursive_and_pure() -> None:
    src = {"type": "object", "properties": {"a": {"type": "object", "properties": {}}}}
    out = _strict_schema(src)
    assert out["additionalProperties"] is False
    assert out["properties"]["a"]["additionalProperties"] is False
    assert "additionalProperties" not in src["properties"]["a"]  # caller's schema not mutated


def test_strip_fence() -> None:
    assert _strip_fence("```python\nprint(1)\n```") == "print(1)\n"
    assert _strip_fence("print(1)") == "print(1)"


def test_keyless_run_marks_llm_and_tamper_not_tested(monkeypatch: pytest.MonkeyPatch) -> None:
    """The honesty chain end to end: with no key, B is 'needs a key' and D is 'not implemented' —
    both under not-tested, neither in attacks_run (so a certificate cannot over-claim)."""
    monkeypatch.delenv("TROVE_LLM", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    config = RunConfig(
        preset="quick",
        attacks=(AttackClass.LLM, AttackClass.TAMPER, AttackClass.MUTATION),
        seed=1,
        unsafe_local=True,
        skip_fix=True,
    )
    ctx = build_engine_context(config)
    assert ctx.llm is None
    result = run_task(load_task(DEMO), config, ctx)
    reasons = {s.attack: s.reason for s in result.attacks_skipped}
    assert AttackClass.TAMPER in reasons
    assert "not implemented" in reasons[AttackClass.TAMPER]
    assert AttackClass.LLM in reasons
    assert "ANTHROPIC_API_KEY" in reasons[AttackClass.LLM]
    assert AttackClass.LLM not in result.attacks_run
    assert AttackClass.TAMPER not in result.attacks_run
